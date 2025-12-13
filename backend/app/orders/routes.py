from flask import jsonify, request, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity
from . import bp
from ..models import Order, OrderItem, CartItem, Product, Address, User, PaymentMethod
from ..email.templates import send_order_confirmation, send_order_status_update, send_shipping_notification
from app import csrf, db
from app.main.utils import validate_address
from datetime import datetime, timedelta
import secrets
import json

@bp.route('/checkout', methods=['POST'])
@jwt_required()
@csrf.exempt
def checkout():
    """Process checkout with enhanced validation"""
    current_user_id = get_jwt_identity()
    user = User.query.get(current_user_id)
    
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    if not user.is_active:
        return jsonify({'error': 'Account is deactivated'}), 403
    
    data = request.get_json()
    
    # Validate required fields
    required_fields = ['shipping_address', 'billing_address', 'payment_method']
    for field in required_fields:
        if field not in data:
            return jsonify({'error': f'{field.replace("_", " ").title()} is required'}), 400
    
    # Get cart items
    cart_items = CartItem.query.filter_by(user_id=current_user_id).all()
    
    if not cart_items:
        return jsonify({'error': 'Cart is empty'}), 400
    
    # Validate cart items and calculate totals
    subtotal = 0
    order_items_data = []
    unavailable_products = []
    
    for cart_item in cart_items:
        product = cart_item.product
        
        # Check product availability
        if not product.is_active:
            unavailable_products.append(f"{product.name} - Product not available")
            continue
        
        if not product.in_stock:
            unavailable_products.append(f"{product.name} - Out of stock")
            continue
        
        if cart_item.quantity > 10:  # Max quantity per item
            cart_item.quantity = 10
        
        # Calculate prices
        item_price = product.discount_price or product.price
        item_subtotal = item_price * cart_item.quantity
        
        order_items_data.append({
            'product': product,
            'quantity': cart_item.quantity,
            'price': item_price,
            'subtotal': item_subtotal
        })
        
        subtotal += item_subtotal
    
    # Check if any products are unavailable
    if unavailable_products:
        return jsonify({
            'error': 'Some products are unavailable',
            'unavailable_items': unavailable_products
        }), 400
    
    if subtotal <= 0:
        return jsonify({'error': 'Invalid order total'}), 400
    
    # Validate addresses
    shipping_address = data.get('shipping_address', {})
    billing_address = data.get('billing_address', {})
    
    shipping_validation = validate_address(shipping_address)
    billing_validation = validate_address(billing_address)
    
    if not shipping_validation['valid']:
        return jsonify({'error': 'Invalid shipping address', 'details': shipping_validation}), 400
    
    if not billing_validation['valid']:
        return jsonify({'error': 'Invalid billing address', 'details': billing_validation}), 400
    
    # Validate payment method
    payment_method = data.get('payment_method', {})
   
    
    if not payment_validation['valid']:
        return jsonify({'error': 'Invalid payment method', 'details': payment_validation}), 400
    
    # Calculate shipping
    shipping_method = data.get('shipping_method', 'standard')
    shipping_cost = calculate_shipping(shipping_method, shipping_address, subtotal)
    
    # Calculate tax
    tax = calculate_tax(subtotal, billing_address, shipping_address)
    
    # Calculate total
    total = subtotal + shipping_cost + tax
    
    # Check if using wallet
    use_wallet = data.get('use_wallet', False)
    wallet_deduction = 0
    
    if use_wallet and user.account_balance > 0:
        # Deduct from wallet (up to order total)
        wallet_deduction = min(user.account_balance, total)
        try:
            user.deduct_from_wallet(
                amount=wallet_deduction,
                reason=f"Order payment - Order #{datetime.now().strftime('%Y%m%d')}",
                reference_id=f"WALLET-{datetime.now().strftime('%Y%m%d%H%M%S')}"
            )
            total -= wallet_deduction
        except ValueError as e:
            return jsonify({'error': str(e)}), 400
    
    # Create order number
    order_number = generate_order_number()
    
    try:
        # Create order
        order = Order(
            order_number=order_number,
            user_id=current_user_id,
            shipping_address=shipping_address,
            billing_address=billing_address,
            shipping_method=shipping_method,
            shipping_cost=shipping_cost,
            subtotal=subtotal,
            tax=tax,
            total=total,
            wallet_deduction=wallet_deduction,
            final_total=total,
            payment_method=payment_method.get('type', 'card'),
            payment_details=payment_method,
            notes=data.get('notes', ''),
            status='pending',
            payment_status='pending' if total > 0 else 'paid',  # If wallet covered entire amount
            ip_address=request.remote_addr,
            user_agent=request.user_agent.string[:200] if request.user_agent else None
        )
        
        db.session.add(order)
        db.session.flush()  # Get order ID
        
        # Create order items
        for item_data in order_items_data:
            order_item = OrderItem(
                order_id=order.id,
                product_id=item_data['product'].id,
                product_sku=item_data['product'].sku,
                product_name=item_data['product'].name,
                product_price=item_data['price'],
                quantity=item_data['quantity'],
                subtotal=item_data['subtotal'],
                product_data={
                    'brand': item_data['product'].brand,
                    'model': item_data['product'].model,
                    'image': item_data['product'].main_image,
                    'specifications': item_data['product'].specifications
                }
            )
            db.session.add(order_item)
        
        # Clear cart
        CartItem.query.filter_by(user_id=current_user_id).delete()
        
        # If using wallet and order is fully paid, mark as paid
        if total == 0:
            order.payment_status = 'paid'
            order.status = 'processing'
        
        db.session.commit()
        
        # Send confirmation email
        try:
            send_order_confirmation(user.email, order, user.first_name)
        except Exception as e:
            current_app.logger.error(f"Failed to send order confirmation email: {e}")
        
        # Log the order creation
        current_app.logger.info(f"Order created: {order_number} for user {user.email}")
        
        return jsonify({
            'message': 'Order created successfully',
            'order': {
                'id': order.id,
                'order_number': order.order_number,
                'total': float(order.total),
                'status': order.status,
                'payment_status': order.payment_status,
                'created_at': order.created_at.isoformat(),
                'items_count': len(order_items_data),
                'wallet_used': float(wallet_deduction)
            },
            'redirect_to_payment': order.payment_status == 'pending'
        }), 201
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Checkout error: {e}")
        return jsonify({'error': 'Failed to process order. Please try again.'}), 500

@bp.route('/', methods=['GET'])
@jwt_required()
def get_orders():
    """Get user's orders with enhanced filtering and pagination"""
    current_user_id = get_jwt_identity()
    
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 10, type=int)
    status = request.args.get('status')
    year = request.args.get('year', type=int)
    search = request.args.get('search')
    
    query = Order.query.filter_by(user_id=current_user_id)
    
    # Filter by status
    if status:
        query = query.filter_by(status=status)
    
    # Filter by year
    if year:
        query = query.filter(db.extract('year', Order.created_at) == year)
    
    # Search by order number
    if search:
        query = query.filter(Order.order_number.ilike(f'%{search}%'))
    
    # Sort by date (newest first)
    query = query.order_by(Order.created_at.desc())
    
    # Get pagination
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    orders = pagination.items
    
    # Prepare orders data
    orders_data = []
    for order in orders:
        orders_data.append({
            'id': order.id,
            'order_number': order.order_number,
            'status': order.status,
            'payment_status': order.payment_status,
            'total': float(order.total),
            'item_count': order.items.count(),
            'created_at': order.created_at.isoformat(),
            'updated_at': order.updated_at.isoformat() if order.updated_at else None,
            'estimated_delivery': order.estimated_delivery.isoformat() if order.estimated_delivery else None
        })
    
    # Get order statistics
    total_orders = Order.query.filter_by(user_id=current_user_id).count()
    total_spent = db.session.query(db.func.sum(Order.total)).filter(
        Order.user_id == current_user_id,
        Order.payment_status == 'paid'
    ).scalar() or 0
    
    # Get available years for filtering
    years = db.session.query(
        db.extract('year', Order.created_at).label('year')
    ).filter_by(user_id=current_user_id).distinct().all()
    
    return jsonify({
        'orders': orders_data,
        'pagination': {
            'page': page,
            'per_page': per_page,
            'total': pagination.total,
            'pages': pagination.pages,
            'has_next': pagination.has_next,
            'has_prev': pagination.has_prev
        },
        'stats': {
            'total_orders': total_orders,
            'total_spent': float(total_spent),
            'average_order_value': float(total_spent / total_orders) if total_orders > 0 else 0
        },
        'filters': {
            'available_years': [year[0] for year in years],
            'available_statuses': ['pending', 'processing', 'shipped', 'delivered', 'cancelled', 'refunded']
        }
    }), 200

@bp.route('/<int:order_id>', methods=['GET'])
@jwt_required()
def get_order(order_id):
    """Get order details with enhanced information"""
    current_user_id = get_jwt_identity()
    order = Order.query.get_or_404(order_id)
    
    # Check ownership or admin
    if order.user_id != current_user_id and not current_user.is_admin:
        return jsonify({'error': 'Unauthorized'}), 403
    
    # Prepare items data
    items_data = []
    for item in order.items:
        product = Product.query.get(item.product_id)
        items_data.append({
            'id': item.id,
            'product_id': item.product_id,
            'product_sku': item.product_sku,
            'product_name': item.product_name,
            'product_price': float(item.product_price),
            'quantity': item.quantity,
            'subtotal': float(item.subtotal),
            'product': {
                'image': product.main_image if product else None,
                'slug': product.slug if product else None,
                'brand': product.brand if product else None,
                'in_stock': product.in_stock if product else None
            } if product else None
        })
    
    # Prepare timeline
    timeline = []
    if order.created_at:
        timeline.append({
            'event': 'Order Placed',
            'timestamp': order.created_at.isoformat(),
            'description': 'Your order has been received'
        })
    
    if order.paid_at:
        timeline.append({
            'event': 'Payment Confirmed',
            'timestamp': order.paid_at.isoformat(),
            'description': 'Payment has been confirmed'
        })
    
    if order.processing_at:
        timeline.append({
            'event': 'Processing',
            'timestamp': order.processing_at.isoformat(),
            'description': 'Your order is being prepared'
        })
    
    if order.shipped_at:
        timeline.append({
            'event': 'Shipped',
            'timestamp': order.shipped_at.isoformat(),
            'description': 'Your order has been shipped'
        })
    
    if order.delivered_at:
        timeline.append({
            'event': 'Delivered',
            'timestamp': order.delivered_at.isoformat(),
            'description': 'Your order has been delivered'
        })
    
    order_data = {
        'id': order.id,
        'order_number': order.order_number,
        'status': order.status,
        'payment_status': order.payment_status,
        'payment_method': order.payment_method,
        'shipping_method': order.shipping_method,
        'shipping_address': order.shipping_address,
        'billing_address': order.billing_address,
        'subtotal': float(order.subtotal),
        'shipping_cost': float(order.shipping_cost),
        'tax': float(order.tax),
        'wallet_deduction': float(order.wallet_deduction or 0),
        'total': float(order.total),
        'final_total': float(order.final_total),
        'notes': order.notes,
        'items': items_data,
        'timeline': timeline,
        'tracking_number': order.tracking_number,
        'tracking_url': order.tracking_url,
        'carrier': order.carrier,
        'created_at': order.created_at.isoformat(),
        'updated_at': order.updated_at.isoformat() if order.updated_at else None,
        'paid_at': order.paid_at.isoformat() if order.paid_at else None,
        'processing_at': order.processing_at.isoformat() if order.processing_at else None,
        'shipped_at': order.shipped_at.isoformat() if order.shipped_at else None,
        'delivered_at': order.delivered_at.isoformat() if order.delivered_at else None,
        'estimated_delivery': order.estimated_delivery.isoformat() if order.estimated_delivery else None,
        'ip_address': order.ip_address,
        'user_agent': order.user_agent
    }
    
    return jsonify({'order': order_data}), 200

@bp.route('/<int:order_id>/cancel', methods=['POST'])
@jwt_required()
def cancel_order(order_id):
    """Cancel an order with enhanced validation"""
    current_user_id = get_jwt_identity()
    order = Order.query.get_or_404(order_id)
    
    # Check ownership
    if order.user_id != current_user_id:
        return jsonify({'error': 'Unauthorized'}), 403
    
    # Check if order can be cancelled
    cancellable_statuses = ['pending', 'processing']
    if order.status not in cancellable_statuses:
        return jsonify({
            'error': f'Order cannot be cancelled in {order.status} status',
            'cancellable_statuses': cancellable_statuses
        }), 400
    
    # Refund wallet deduction if any
    if order.wallet_deduction and order.wallet_deduction > 0:
        user = User.query.get(current_user_id)
        try:
            user.add_to_wallet(
                amount=order.wallet_deduction,
                reason=f"Order cancellation refund - Order #{order.order_number}",
                reference_id=f"REFUND-{order.order_number}"
            )
        except ValueError as e:
            current_app.logger.error(f"Failed to refund wallet: {e}")
    
    # Update order status
    order.status = 'cancelled'
    order.cancelled_at = datetime.utcnow()
    order.cancellation_reason = request.json.get('reason', 'Customer request')
    
    db.session.commit()
    
    # Send cancellation email
    try:
        user = User.query.get(current_user_id)
        send_order_status_update(user.email, order, 'cancelled')
    except Exception as e:
        current_app.logger.error(f"Failed to send cancellation email: {e}")
    
    return jsonify({
        'message': 'Order cancelled successfully',
        'order': {
            'id': order.id,
            'order_number': order.order_number,
            'status': order.status,
            'refunded_to_wallet': float(order.wallet_deduction or 0)
        }
    }), 200

@bp.route('/<int:order_id>/track', methods=['GET'])
@jwt_required()
def track_order(order_id):
    """Get order tracking information"""
    current_user_id = get_jwt_identity()
    order = Order.query.get_or_404(order_id)
    
    # Check ownership
    if order.user_id != current_user_id and not current_user.is_admin:
        return jsonify({'error': 'Unauthorized'}), 403
    
    if not order.tracking_number:
        return jsonify({'error': 'No tracking information available'}), 404
    
    tracking_info = {
        'order_number': order.order_number,
        'tracking_number': order.tracking_number,
        'carrier': order.carrier,
        'tracking_url': order.tracking_url,
        'status': order.status,
        'shipping_address': {
            'recipient': order.shipping_address.get('full_name'),
            'address': f"{order.shipping_address.get('street_address')}, {order.shipping_address.get('city')}",
            'estimated_delivery': order.estimated_delivery.isoformat() if order.estimated_delivery else None
        },
        'timeline': []
    }
    
    # Add timeline events
    if order.created_at:
        tracking_info['timeline'].append({
            'event': 'Order Placed',
            'timestamp': order.created_at.isoformat(),
            'status': 'completed'
        })
    
    if order.processing_at:
        tracking_info['timeline'].append({
            'event': 'Processing',
            'timestamp': order.processing_at.isoformat(),
            'status': 'completed'
        })
    
    if order.shipped_at:
        tracking_info['timeline'].append({
            'event': 'Shipped',
            'timestamp': order.shipped_at.isoformat(),
            'status': 'completed',
            'details': f'Shipped via {order.carrier}' if order.carrier else 'Shipped'
        })
    
    # Add estimated delivery if available
    if order.estimated_delivery:
        tracking_info['timeline'].append({
            'event': 'Estimated Delivery',
            'timestamp': order.estimated_delivery.isoformat(),
            'status': 'pending'
        })
    
    if order.delivered_at:
        tracking_info['timeline'].append({
            'event': 'Delivered',
            'timestamp': order.delivered_at.isoformat(),
            'status': 'completed',
            'details': 'Delivered successfully'
        })
    
    return jsonify({'tracking': tracking_info}), 200

@bp.route('/<int:order_id>/invoice', methods=['GET'])
@jwt_required()
def get_invoice(order_id):
    """Generate invoice for order"""
    current_user_id = get_jwt_identity()
    order = Order.query.get_or_404(order_id)
    
    # Check ownership
    if order.user_id != current_user_id and not current_user.is_admin:
        return jsonify({'error': 'Unauthorized'}), 403
    
    # Prepare invoice data
    invoice_data = {
        'invoice_number': f"INV-{order.order_number}",
        'order_number': order.order_number,
        'invoice_date': datetime.utcnow().isoformat(),
        'due_date': (datetime.utcnow() + timedelta(days=30)).isoformat(),
        'bill_to': order.billing_address,
        'ship_to': order.shipping_address,
        'items': [],
        'summary': {
            'subtotal': float(order.subtotal),
            'shipping': float(order.shipping_cost),
            'tax': float(order.tax),
            'wallet_deduction': float(order.wallet_deduction or 0),
            'total': float(order.total)
        },
        'payment_method': order.payment_method,
        'payment_status': order.payment_status,
        'company_info': {
            'name': 'OneTime Scalable',
            'address': '123 Tech Street, Silicon Valley, CA 94000',
            'phone': '+1 (555) 123-4567',
            'email': 'billing@onetime.com',
            'website': 'https://onetime.com',
            'tax_id': 'TAX-123-456-789'
        }
    }
    
    # Add items
    for item in order.items:
        invoice_data['items'].append({
            'description': item.product_name,
            'sku': item.product_sku,
            'quantity': item.quantity,
            'unit_price': float(item.product_price),
            'total': float(item.subtotal)
        })
    
    return jsonify({'invoice': invoice_data}), 200

@bp.route('/stats', methods=['GET'])
@jwt_required()
def get_order_stats():
    """Get user's order statistics"""
    current_user_id = get_jwt_identity()
    
    # Total orders
    total_orders = Order.query.filter_by(user_id=current_user_id).count()
    
    # Orders by status
    orders_by_status = db.session.query(
        Order.status,
        db.func.count(Order.id).label('count')
    ).filter_by(user_id=current_user_id).group_by(Order.status).all()
    
    # Total spent
    total_spent = db.session.query(db.func.sum(Order.total)).filter(
        Order.user_id == current_user_id,
        Order.payment_status == 'paid'
    ).scalar() or 0
    
    # Average order value
    avg_order_value = total_spent / total_orders if total_orders > 0 else 0
    
    # Orders this year
    current_year = datetime.now().year
    orders_this_year = Order.query.filter(
        Order.user_id == current_user_id,
        db.extract('year', Order.created_at) == current_year
    ).count()
    
    # Monthly spending (last 6 months)
    six_months_ago = datetime.now() - timedelta(days=180)
    monthly_spending = db.session.query(
        db.func.date_trunc('month', Order.created_at).label('month'),
        db.func.sum(Order.total).label('total')
    ).filter(
        Order.user_id == current_user_id,
        Order.created_at >= six_months_ago,
        Order.payment_status == 'paid'
    ).group_by('month').order_by('month').all()
    
    stats = {
        'total_orders': total_orders,
        'total_spent': float(total_spent),
        'average_order_value': float(avg_order_value),
        'orders_this_year': orders_this_year,
        'orders_by_status': {status: count for status, count in orders_by_status},
        'monthly_spending': [
            {'month': month.strftime('%Y-%m'), 'total': float(total)}
            for month, total in monthly_spending
        ]
    }
    
    return jsonify({'stats': stats}), 200

def calculate_shipping(shipping_method, address, order_total):
    """Calculate shipping cost based on method and location"""
    base_costs = {
        'standard': 5.99,
        'express': 12.99,
        'overnight': 24.99
    }
    
    base_cost = base_costs.get(shipping_method, 5.99)
    
    # Adjust for remote locations
    country = address.get('country', '').lower()
    remote_countries = ['australia', 'new zealand', 'japan', 'china']
    
    if country in remote_countries:
        base_cost *= 1.5  # 50% surcharge for remote locations
    
    # Free shipping for orders over $299
    if order_total >= 299:
        return 0.0
    
    return round(base_cost, 2)

def calculate_tax(subtotal, billing_address, shipping_address=None):
    """Calculate tax based on address with enhanced logic"""
    # Use billing address for tax calculation
    state = billing_address.get('state', '').upper()
    country = billing_address.get('country', '').lower()
    
    # US state tax rates (simplified)
    us_tax_rates = {
        'KN': 0.0825,  # Kenya
        'UG': 0.08875, # Uganda
        'TZ': 0.0625,  # Tanzania
        
    }
    
    # International tax rates (VAT/GST)
    international_tax_rates = {
        'canada': 0.13,   # HST in some provinces
        'united kingdom': 0.20,  # VAT
        'australia': 0.10,  # GST
        'germany': 0.19,   # VAT
        'france': 0.20,    # VAT
    }
    
    # Determine tax rate
    if country == 'us' and state in us_tax_rates:
        tax_rate = us_tax_rates[state]
    elif country in international_tax_rates:
        tax_rate = international_tax_rates[country]
    else:
        tax_rate = 0.08  # Default 8%
    
    # Calculate tax
    tax = subtotal * tax_rate
    
    # Round to nearest cent
    return round(tax, 2)

def generate_order_number():
    """Generate unique order number"""
    timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
    random_part = secrets.token_hex(3).upper()
    return f"ORD-{timestamp}-{random_part}"

@bp.route('/pre-checkout', methods=['POST'])
@jwt_required()
def pre_checkout():
    """Validate cart and calculate totals before checkout"""
    current_user_id = get_jwt_identity()
    
    data = request.get_json()
    shipping_address = data.get('shipping_address', {})
    billing_address = data.get('billing_address', {})
    shipping_method = data.get('shipping_method', 'standard')
    
    # Get cart items
    cart_items = CartItem.query.filter_by(user_id=current_user_id).all()
    
    if not cart_items:
        return jsonify({'error': 'Cart is empty'}), 400
    
    # Calculate subtotal and validate items
    subtotal = 0
    items = []
    warnings = []
    
    for cart_item in cart_items:
        product = cart_item.product
        
        item_info = {
            'id': product.id,
            'name': product.name,
            'price': float(product.discount_price or product.price),
            'quantity': cart_item.quantity,
            'in_stock': product.in_stock,
            'is_active': product.is_active
        }
        
        items.append(item_info)
        
        if not product.is_active:
            warnings.append(f"{product.name} is no longer available")
        elif not product.in_stock:
            warnings.append(f"{product.name} is out of stock")
        else:
            subtotal += item_info['price'] * cart_item.quantity
    
    # Calculate shipping
    shipping_cost = calculate_shipping(shipping_method, shipping_address, subtotal)
    
    # Calculate tax
    tax = calculate_tax(subtotal, billing_address, shipping_address)
    
    # Calculate total
    total = subtotal + shipping_cost + tax
    
    # Get user wallet balance
    user = User.query.get(current_user_id)
    wallet_balance = float(user.account_balance) if user else 0
    
    return jsonify({
        'summary': {
            'subtotal': round(subtotal, 2),
            'shipping': round(shipping_cost, 2),
            'tax': round(tax, 2),
            'total': round(total, 2),
            'item_count': len(cart_items),
            'wallet_balance': round(wallet_balance, 2),
            'can_use_wallet': wallet_balance > 0
        },
        'items': items,
        'warnings': warnings,
        'address_validation': {
            'shipping': validate_address(shipping_address),
            'billing': validate_address(billing_address)
        }
    }), 200