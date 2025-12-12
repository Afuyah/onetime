from flask import jsonify, request
from flask_login import login_required, current_user
from . import bp
from ..models import Order, OrderItem, CartItem, Product, Address
from ..email.templates import send_order_confirmation, send_order_status_update
from app import csrf,db
import secrets
from datetime import datetime

@bp.route('/checkout', methods=['POST'])
@login_required
@csrf.exempt
def checkout():
    """Process checkout"""
    data = request.get_json()
    
    # Get cart items
    cart_items = CartItem.query.filter_by(user_id=current_user.id).all()
    
    if not cart_items:
        return jsonify({'error': 'Cart is empty'}), 400
    
    # Validate cart items
    subtotal = 0
    order_items_data = []
    
    for cart_item in cart_items:
        product = cart_item.product
        
        if not product.is_active or not product.in_stock:
            return jsonify({'error': f'Product {product.name} is not available'}), 400
        
        item_price = product.discount_price or product.price
        item_subtotal = item_price * cart_item.quantity
        
        order_items_data.append({
            'product': product,
            'quantity': cart_item.quantity,
            'price': item_price,
            'subtotal': item_subtotal
        })
        
        subtotal += item_subtotal
    
    # Calculate totals
    shipping_cost = calculate_shipping(data.get('shipping_method', 'standard'))
    tax = calculate_tax(subtotal, data.get('billing_address', {}))
    total = subtotal + shipping_cost + tax
    
    # Create order number
    order_number = f"ORD-{datetime.now().strftime('%Y%m%d')}-{secrets.token_hex(4).upper()}"
    
    # Create order
    order = Order(
        order_number=order_number,
        user_id=current_user.id,
        shipping_address=data.get('shipping_address'),
        billing_address=data.get('billing_address'),
        subtotal=subtotal,
        shipping_cost=shipping_cost,
        tax=tax,
        total=total,
        payment_method=data.get('payment_method'),
        status='pending',
        payment_status='pending'
    )
    
    db.session.add(order)
    db.session.flush()  # Get order ID
    
    # Create order items
    for item_data in order_items_data:
        order_item = OrderItem(
            order_id=order.id,
            product_id=item_data['product'].id,
            product_name=item_data['product'].name,
            product_price=item_data['price'],
            quantity=item_data['quantity'],
            subtotal=item_data['subtotal']
        )
        db.session.add(order_item)
    
    # Clear cart
    CartItem.query.filter_by(user_id=current_user.id).delete()
    
    db.session.commit()
    
    # Send confirmation email
    send_order_confirmation(current_user.email, order, current_user.first_name)
    
    return jsonify({
        'message': 'Order created successfully',
        'order': {
            'id': order.id,
            'order_number': order.order_number,
            'total': order.total,
            'status': order.status,
            'created_at': order.created_at.isoformat()
        }
    }), 201

@bp.route('/', methods=['GET'])
@login_required
def get_orders():
    """Get user's orders"""
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 10, type=int)
    
    query = Order.query.filter_by(user_id=current_user.id)
    
    # Filter by status
    status = request.args.get('status')
    if status:
        query = query.filter_by(status=status)
    
    # Sort by date
    query = query.order_by(Order.created_at.desc())
    
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    orders = pagination.items
    
    orders_data = []
    for order in orders:
        orders_data.append({
            'id': order.id,
            'order_number': order.order_number,
            'status': order.status,
            'payment_status': order.payment_status,
            'total': order.total,
            'item_count': len(order.items),
            'created_at': order.created_at.isoformat(),
            'updated_at': order.updated_at.isoformat()
        })
    
    return jsonify({
        'orders': orders_data,
        'pagination': {
            'page': page,
            'per_page': per_page,
            'total': pagination.total,
            'pages': pagination.pages
        }
    }), 200

@bp.route('/<int:order_id>', methods=['GET'])
@login_required
def get_order(order_id):
    """Get order details"""
    order = Order.query.get_or_404(order_id)
    
    # Check ownership or admin
    if order.user_id != current_user.id and not current_user.is_admin:
        return jsonify({'error': 'Unauthorized'}), 403
    
    items_data = []
    for item in order.items:
        items_data.append({
            'id': item.id,
            'product_id': item.product_id,
            'product_name': item.product_name,
            'product_price': item.product_price,
            'quantity': item.quantity,
            'subtotal': item.subtotal
        })
    
    order_data = {
        'id': order.id,
        'order_number': order.order_number,
        'status': order.status,
        'payment_status': order.payment_status,
        'payment_method': order.payment_method,
        'shipping_address': order.shipping_address,
        'billing_address': order.billing_address,
        'subtotal': order.subtotal,
        'shipping_cost': order.shipping_cost,
        'tax': order.tax,
        'total': order.total,
        'items': items_data,
        'created_at': order.created_at.isoformat(),
        'updated_at': order.updated_at.isoformat()
    }
    
    return jsonify({'order': order_data}), 200

@bp.route('/<int:order_id>/cancel', methods=['POST'])
@login_required
def cancel_order(order_id):
    """Cancel an order"""
    order = Order.query.get_or_404(order_id)
    
    # Check ownership
    if order.user_id != current_user.id:
        return jsonify({'error': 'Unauthorized'}), 403
    
    # Check if order can be cancelled
    if order.status not in ['pending', 'processing']:
        return jsonify({'error': 'Order cannot be cancelled'}), 400
    
    order.status = 'cancelled'
    db.session.commit()
    
    # Send cancellation email
    send_order_status_update(current_user.email, order, 'cancelled')
    
    return jsonify({'message': 'Order cancelled successfully'}), 200

def calculate_shipping(shipping_method):
    """Calculate shipping cost"""
    shipping_costs = {
        'standard': 5.99,
        'express': 12.99,
        'overnight': 24.99
    }
    return shipping_costs.get(shipping_method, 5.99)

def calculate_tax(subtotal, billing_address):
    """Calculate tax based on address"""
    # Simplified tax calculation
    # In production, use tax APIs or more complex logic
    tax_rate = 0.08  # 8% tax rate
    return subtotal * tax_rate