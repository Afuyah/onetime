from flask import jsonify, request, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity, get_jwt
from . import bp
from ..models import Order, Product, User, db, Category, Review, CartItem, Wishlist
from ..email.templates import send_order_status_update, send_admin_notification
from app import csrf,db
from functools import wraps
from datetime import datetime, timedelta
import json
from sqlalchemy import func, desc

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        try:
            # Get current user from JWT
            current_user_id = get_jwt_identity()
            user = User.query.get(current_user_id)
            
            if not user or not user.is_active:
                return jsonify({'error': 'User not found or inactive'}), 404
            
            if not user.is_admin:
                return jsonify({'error': 'Admin access required'}), 403
            
            return f(*args, **kwargs, current_user=user)
        except Exception as e:
            current_app.logger.error(f"Admin required decorator error: {e}")
            return jsonify({'error': 'Authorization failed'}), 401
    
    return decorated_function

@bp.route('/dashboard', methods=['GET'])
@jwt_required()
@admin_required
def dashboard(current_user=None):
    """Admin dashboard statistics"""
    try:
        # Get date ranges
        today = datetime.utcnow().date()
        yesterday = today - timedelta(days=1)
        week_ago = today - timedelta(days=7)
        month_ago = today - timedelta(days=30)
        
        # Total counts
        total_orders = Order.query.count()
        total_users = User.query.filter_by(is_active=True).count()
        total_products = Product.query.filter_by(is_active=True).count()
        
        # Today's stats
        today_orders = Order.query.filter(
            func.date(Order.created_at) == today
        ).count()
        
        today_revenue_result = db.session.query(
            func.sum(Order.total).label('total')
        ).filter(
            func.date(Order.created_at) == today,
            Order.payment_status == 'paid'
        ).first()
        
        today_revenue = float(today_revenue_result.total or 0)
        
        # Yesterday's stats for comparison
        yesterday_orders = Order.query.filter(
            func.date(Order.created_at) == yesterday
        ).count()
        
        yesterday_revenue_result = db.session.query(
            func.sum(Order.total).label('total')
        ).filter(
            func.date(Order.created_at) == yesterday,
            Order.payment_status == 'paid'
        ).first()
        
        yesterday_revenue = float(yesterday_revenue_result.total or 0)
        
        # Weekly stats
        weekly_orders = Order.query.filter(
            Order.created_at >= week_ago
        ).count()
        
        weekly_revenue_result = db.session.query(
            func.sum(Order.total).label('total')
        ).filter(
            Order.created_at >= week_ago,
            Order.payment_status == 'paid'
        ).first()
        
        weekly_revenue = float(weekly_revenue_result.total or 0)
        
        # Monthly stats
        monthly_orders = Order.query.filter(
            Order.created_at >= month_ago
        ).count()
        
        monthly_revenue_result = db.session.query(
            func.sum(Order.total).label('total')
        ).filter(
            Order.created_at >= month_ago,
            Order.payment_status == 'paid'
        ).first()
        
        monthly_revenue = float(monthly_revenue_result.total or 0)
        
        # Calculate growth percentages
        order_growth = 0
        revenue_growth = 0
        
        if yesterday_orders > 0:
            order_growth = ((today_orders - yesterday_orders) / yesterday_orders) * 100
        
        if yesterday_revenue > 0:
            revenue_growth = ((today_revenue - yesterday_revenue) / yesterday_revenue) * 100
        
        # Get order status distribution
        status_distribution = db.session.query(
            Order.status,
            func.count(Order.id).label('count')
        ).group_by(Order.status).all()
        
        status_data = {status: count for status, count in status_distribution}
        
        # Get recent orders
        recent_orders = Order.query.order_by(desc(Order.created_at)).limit(10).all()
        
        orders_data = []
        for order in recent_orders:
            user = order.user
            orders_data.append({
                'id': order.id,
                'order_number': order.order_number,
                'customer': {
                    'id': user.id,
                    'email': user.email,
                    'name': user.get_full_name()
                },
                'total': float(order.total),
                'status': order.status,
                'payment_status': order.payment_status,
                'created_at': order.created_at.isoformat() if order.created_at else None
            })
        
        # Get top selling products
        top_products = db.session.query(
            Product.id,
            Product.name,
            Product.sku,
            func.sum(OrderItem.quantity).label('total_sold')
        ).join(OrderItem).join(Order).filter(
            Order.payment_status == 'paid',
            Order.created_at >= month_ago
        ).group_by(Product.id).order_by(desc('total_sold')).limit(5).all()
        
        top_products_data = []
        for product in top_products:
            top_products_data.append({
                'id': product.id,
                'name': product.name,
                'sku': product.sku,
                'total_sold': product.total_sold or 0
            })
        
        return jsonify({
            'stats': {
                'total': {
                    'orders': total_orders,
                    'users': total_users,
                    'products': total_products
                },
                'today': {
                    'orders': today_orders,
                    'revenue': today_revenue,
                    'order_growth': order_growth,
                    'revenue_growth': revenue_growth
                },
                'weekly': {
                    'orders': weekly_orders,
                    'revenue': weekly_revenue
                },
                'monthly': {
                    'orders': monthly_orders,
                    'revenue': monthly_revenue
                },
                'status_distribution': status_data
            },
            'recent_orders': orders_data,
            'top_products': top_products_data,
            'timestamp': datetime.utcnow().isoformat()
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"Dashboard error: {e}")
        return jsonify({'error': 'Failed to load dashboard data'}), 500

@bp.route('/orders', methods=['GET'])
@jwt_required()
@admin_required
def admin_orders(current_user=None):
    """Get all orders with filtering and pagination (admin)"""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 20, type=int)
        status = request.args.get('status')
        payment_status = request.args.get('payment_status')
        search = request.args.get('search')
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        
        query = Order.query
        
        # Apply filters
        if status:
            query = query.filter_by(status=status)
        
        if payment_status:
            query = query.filter_by(payment_status=payment_status)
        
        if search:
            query = query.filter(
                db.or_(
                    Order.order_number.ilike(f'%{search}%'),
                    Order.user.has(User.email.ilike(f'%{search}%')),
                    Order.user.has(User.first_name.ilike(f'%{search}%')),
                    Order.user.has(User.last_name.ilike(f'%{search}%'))
                )
            )
        
        # Date range filter
        if start_date:
            try:
                start_date_obj = datetime.fromisoformat(start_date.replace('Z', '+00:00'))
                query = query.filter(Order.created_at >= start_date_obj)
            except ValueError:
                pass
        
        if end_date:
            try:
                end_date_obj = datetime.fromisoformat(end_date.replace('Z', '+00:00'))
                query = query.filter(Order.created_at <= end_date_obj)
            except ValueError:
                pass
        
        # Sort
        sort_by = request.args.get('sort_by', 'created_at')
        sort_order = request.args.get('sort_order', 'desc')
        
        if sort_by == 'total':
            if sort_order == 'asc':
                query = query.order_by(Order.total.asc())
            else:
                query = query.order_by(Order.total.desc())
        else:  # default sort by created_at
            if sort_order == 'asc':
                query = query.order_by(Order.created_at.asc())
            else:
                query = query.order_by(desc(Order.created_at))
        
        # Pagination
        pagination = query.paginate(page=page, per_page=per_page, error_out=False)
        orders = pagination.items
        
        orders_data = []
        for order in orders:
            user = order.user
            orders_data.append({
                'id': order.id,
                'order_number': order.order_number,
                'customer': {
                    'id': user.id,
                    'email': user.email,
                    'name': user.get_full_name(),
                    'avatar_url': user.avatar_url
                },
                'status': order.status,
                'payment_status': order.payment_status,
                'payment_method': order.payment_method,
                'total': float(order.total),
                'subtotal': float(order.subtotal),
                'shipping_cost': float(order.shipping_cost),
                'tax': float(order.tax),
                'item_count': len(order.items),
                'shipping_address': order.shipping_address,
                'billing_address': order.billing_address,
                'created_at': order.created_at.isoformat() if order.created_at else None,
                'updated_at': order.updated_at.isoformat() if order.updated_at else None
            })
        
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
            'filters': {
                'status': status,
                'payment_status': payment_status,
                'search': search,
                'start_date': start_date,
                'end_date': end_date
            }
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"Admin orders error: {e}")
        return jsonify({'error': 'Failed to fetch orders'}), 500

@bp.route('/orders/<int:order_id>', methods=['GET'])
@jwt_required()
@admin_required
def get_order_detail(order_id, current_user=None):
    """Get order details (admin)"""
    try:
        order = Order.query.get_or_404(order_id)
        user = order.user
        
        # Get order items with product details
        items_data = []
        for item in order.items:
            product = Product.query.get(item.product_id)
            items_data.append({
                'id': item.id,
                'product': {
                    'id': product.id,
                    'name': product.name,
                    'sku': product.sku,
                    'price': float(product.price),
                    'main_image': product.main_image
                } if product else None,
                'product_name': item.product_name,
                'product_price': float(item.product_price),
                'quantity': item.quantity,
                'subtotal': float(item.subtotal)
            })
        
        order_data = {
            'id': order.id,
            'order_number': order.order_number,
            'customer': {
                'id': user.id,
                'email': user.email,
                'username': user.username,
                'name': user.get_full_name(),
                'phone': user.phone,
                'avatar_url': user.avatar_url
            },
            'status': order.status,
            'payment_status': order.payment_status,
            'payment_method': order.payment_method,
            'transaction_id': order.transaction_id,
            'shipping_address': order.shipping_address,
            'billing_address': order.billing_address,
            'subtotal': float(order.subtotal),
            'shipping_cost': float(order.shipping_cost),
            'tax': float(order.tax),
            'total': float(order.total),
            'items': items_data,
            'created_at': order.created_at.isoformat() if order.created_at else None,
            'updated_at': order.updated_at.isoformat() if order.updated_at else None
        }
        
        return jsonify({'order': order_data}), 200
        
    except Exception as e:
        current_app.logger.error(f"Order detail error: {e}")
        return jsonify({'error': 'Failed to fetch order details'}), 500

@bp.route('/orders/<int:order_id>', methods=['PUT'])
@jwt_required()
@admin_required
@csrf.exempt
def update_order(order_id, current_user=None):
    """Update order status (admin)"""
    try:
        order = Order.query.get_or_404(order_id)
        data = request.get_json()
        
        updates = {}
        
        if 'status' in data and data['status'] != order.status:
            old_status = order.status
            order.status = data['status']
            updates['status'] = data['status']
            
            # Update timestamp
            order.updated_at = datetime.utcnow()
            
            # Send status update email
            try:
                send_order_status_update(order.user.email, order, data['status'])
            except Exception as e:
                current_app.logger.error(f"Failed to send status update email: {e}")
        
        if 'payment_status' in data and data['payment_status'] != order.payment_status:
            order.payment_status = data['payment_status']
            updates['payment_status'] = data['payment_status']
            order.updated_at = datetime.utcnow()
        
        if 'tracking_number' in data:
            order.tracking_number = data['tracking_number']
            updates['tracking_number'] = data['tracking_number']
            order.updated_at = datetime.utcnow()
        
        if 'notes' in data:
            order.admin_notes = data['notes']
            updates['notes'] = data['notes']
        
        db.session.commit()
        
        # Send admin notification for significant updates
        if updates:
            try:
                send_admin_notification('order_updated', {
                    'order_id': order.id,
                    'order_number': order.order_number,
                    'updated_by': current_user.email,
                    'updates': updates,
                    'timestamp': datetime.utcnow().isoformat()
                })
            except Exception as e:
                current_app.logger.error(f"Failed to send admin notification: {e}")
        
        return jsonify({
            'message': 'Order updated successfully',
            'order': {
                'id': order.id,
                'order_number': order.order_number,
                'status': order.status,
                'payment_status': order.payment_status
            }
        }), 200
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Update order error: {e}")
        return jsonify({'error': 'Failed to update order'}), 500

@bp.route('/products', methods=['POST'])
@jwt_required()
@admin_required
@csrf.exempt
def create_product(current_user=None):
    """Create new product (admin)"""
    try:
        data = request.get_json()
        
        # Validate required fields
        required_fields = ['name', 'sku', 'price', 'category_id']
        for field in required_fields:
            if field not in data:
                return jsonify({'error': f'{field} is required'}), 400
        
        # Check if SKU already exists
        existing_product = Product.query.filter_by(sku=data['sku']).first()
        if existing_product:
            return jsonify({'error': 'SKU already exists'}), 400
        
        # Validate category exists
        category = Category.query.get(data['category_id'])
        if not category:
            return jsonify({'error': 'Category not found'}), 404
        
        # Generate slug from name
        from slugify import slugify
        slug = slugify(data['name'])
        
        # Check if slug exists
        counter = 1
        original_slug = slug
        while Product.query.filter_by(slug=slug).first():
            slug = f"{original_slug}-{counter}"
            counter += 1
        
        # Create product
        product = Product(
            name=data['name'],
            sku=data['sku'],
            slug=slug,
            description=data.get('description', ''),
            price=float(data['price']),
            discount_price=float(data['discount_price']) if data.get('discount_price') else None,
            category_id=data['category_id'],
            brand=data.get('brand'),
            model=data.get('model'),
            specifications=data.get('specifications', {}),
            main_image=data.get('main_image'),
            images=data.get('images', []),
            in_stock=data.get('in_stock', True),
            is_featured=data.get('is_featured', False),
            is_active=data.get('is_active', True),
            weight=data.get('weight'),
            dimensions=data.get('dimensions'),
            warranty_months=data.get('warranty_months'),
            created_by=current_user.id
        )
        
        db.session.add(product)
        db.session.commit()
        
        return jsonify({
            'message': 'Product created successfully',
            'product': {
                'id': product.id,
                'name': product.name,
                'sku': product.sku,
                'slug': product.slug,
                'price': float(product.price),
                'category_id': product.category_id
            }
        }), 201
        
    except ValueError as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 400
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Create product error: {e}")
        return jsonify({'error': 'Failed to create product'}), 500

@bp.route('/products/<int:product_id>', methods=['PUT'])
@jwt_required()
@admin_required
@csrf.exempt
def update_product(product_id, current_user=None):
    """Update product (admin)"""
    try:
        product = Product.query.get_or_404(product_id)
        data = request.get_json()
        
        updatable_fields = [
            'name', 'description', 'price', 'discount_price',
            'category_id', 'brand', 'model', 'specifications',
            'main_image', 'images', 'in_stock', 'is_featured', 'is_active',
            'weight', 'dimensions', 'warranty_months'
        ]
        
        updated = False
        for field in updatable_fields:
            if field in data:
                if field == 'price' or field == 'discount_price':
                    setattr(product, field, float(data[field]) if data[field] is not None else None)
                else:
                    setattr(product, field, data[field])
                updated = True
        
        # Update slug if name changed
        if 'name' in data:
            from slugify import slugify
            slug = slugify(data['name'])
            
            # Check if slug exists (excluding current product)
            counter = 1
            original_slug = slug
            while Product.query.filter(Product.slug == slug, Product.id != product.id).first():
                slug = f"{original_slug}-{counter}"
                counter += 1
            
            product.slug = slug
        
        if updated:
            product.updated_by = current_user.id
            product.updated_at = datetime.utcnow()
            db.session.commit()
        
        return jsonify({
            'message': 'Product updated successfully',
            'product': {
                'id': product.id,
                'name': product.name,
                'sku': product.sku,
                'slug': product.slug,
                'price': float(product.price),
                'is_active': product.is_active
            }
        }), 200
        
    except ValueError as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 400
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Update product error: {e}")
        return jsonify({'error': 'Failed to update product'}), 500

@bp.route('/products/<int:product_id>', methods=['DELETE'])
@jwt_required()
@admin_required
def delete_product(product_id, current_user=None):
    """Delete product (admin) - soft delete"""
    try:
        product = Product.query.get_or_404(product_id)
        
        # Check if product has orders
        has_orders = OrderItem.query.filter_by(product_id=product_id).first() is not None
        
        if has_orders:
            # Soft delete by marking as inactive
            product.is_active = False
            product.updated_by = current_user.id
            product.updated_at = datetime.utcnow()
            message = 'Product marked as inactive (has existing orders)'
        else:
            # Hard delete
            db.session.delete(product)
            message = 'Product deleted successfully'
        
        db.session.commit()
        
        return jsonify({'message': message}), 200
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Delete product error: {e}")
        return jsonify({'error': 'Failed to delete product'}), 500

@bp.route('/users', methods=['GET'])
@jwt_required()
@admin_required
def get_users(current_user=None):
    """Get all users with filtering and pagination (admin)"""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 20, type=int)
        search = request.args.get('search')
        role = request.args.get('role')  # admin, staff, customer
        status = request.args.get('status')  # active, inactive
        verified = request.args.get('verified')  # email_verified, phone_verified
        
        query = User.query
        
        # Apply filters
        if search:
            query = query.filter(
                db.or_(
                    User.email.ilike(f'%{search}%'),
                    User.username.ilike(f'%{search}%'),
                    User.first_name.ilike(f'%{search}%'),
                    User.last_name.ilike(f'%{search}%'),
                    User.phone.ilike(f'%{search}%')
                )
            )
        
        if role == 'admin':
            query = query.filter_by(is_admin=True)
        elif role == 'staff':
            query = query.filter_by(is_staff=True)
        elif role == 'customer':
            query = query.filter(User.is_admin == False, User.is_staff == False)
        
        if status == 'active':
            query = query.filter_by(is_active=True)
        elif status == 'inactive':
            query = query.filter_by(is_active=False)
        
        if verified == 'email':
            query = query.filter_by(email_verified=True)
        elif verified == 'phone':
            query = query.filter_by(phone_verified=True)
        
        # Sort
        sort_by = request.args.get('sort_by', 'created_at')
        sort_order = request.args.get('sort_order', 'desc')
        
        if sort_by == 'last_login':
            if sort_order == 'asc':
                query = query.order_by(User.last_login.asc())
            else:
                query = query.order_by(desc(User.last_login))
        elif sort_by == 'orders':
            # Sort by order count
            subquery = db.session.query(
                Order.user_id,
                func.count(Order.id).label('order_count')
            ).group_by(Order.user_id).subquery()
            
            query = query.outerjoin(subquery, User.id == subquery.c.user_id)
            if sort_order == 'asc':
                query = query.order_by(subquery.c.order_count.asc())
            else:
                query = query.order_by(desc(subquery.c.order_count))
        else:  # default sort by created_at
            if sort_order == 'asc':
                query = query.order_by(User.created_at.asc())
            else:
                query = query.order_by(desc(User.created_at))
        
        # Pagination
        pagination = query.paginate(page=page, per_page=per_page, error_out=False)
        users = pagination.items
        
        # Get order counts for each user
        user_ids = [user.id for user in users]
        order_counts = {}
        if user_ids:
            counts = db.session.query(
                Order.user_id,
                func.count(Order.id).label('order_count')
            ).filter(Order.user_id.in_(user_ids)).group_by(Order.user_id).all()
            
            order_counts = {user_id: count for user_id, count in counts}
        
        users_data = []
        for user in users:
            users_data.append({
                'id': user.id,
                'email': user.email,
                'username': user.username,
                'first_name': user.first_name,
                'last_name': user.last_name,
                'full_name': user.get_full_name(),
                'avatar_url': user.avatar_url,
                'phone': user.phone,
                'is_admin': user.is_admin,
                'is_staff': user.is_staff,
                'is_active': user.is_active,
                'email_verified': user.email_verified,
                'phone_verified': user.phone_verified,
                'two_factor_enabled': user.two_factor_enabled,
                'account_balance': float(user.account_balance),
                'loyalty_points': user.loyalty_points,
                'order_count': order_counts.get(user.id, 0),
                'created_at': user.created_at.isoformat() if user.created_at else None,
                'last_login': user.last_login.isoformat() if user.last_login else None
            })
        
        return jsonify({
            'users': users_data,
            'pagination': {
                'page': page,
                'per_page': per_page,
                'total': pagination.total,
                'pages': pagination.pages,
                'has_next': pagination.has_next,
                'has_prev': pagination.has_prev
            },
            'filters': {
                'search': search,
                'role': role,
                'status': status,
                'verified': verified
            }
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"Get users error: {e}")
        return jsonify({'error': 'Failed to fetch users'}), 500

@bp.route('/users/<int:user_id>', methods=['GET'])
@jwt_required()
@admin_required
def get_user_detail(user_id, current_user=None):
    """Get user details (admin)"""
    try:
        user = User.query.get_or_404(user_id)
        
        # Get user statistics
        order_count = user.orders.count()
        total_spent = db.session.query(
            func.sum(Order.total)
        ).filter_by(
            user_id=user_id,
            payment_status='paid'
        ).scalar() or 0
        
        cart_items = user.cart_items.count()
        wishlist_items = user.wishlist_items.count()
        
        # Get recent orders
        recent_orders = user.orders.order_by(desc(Order.created_at)).limit(5).all()
        
        recent_orders_data = []
        for order in recent_orders:
            recent_orders_data.append({
                'id': order.id,
                'order_number': order.order_number,
                'total': float(order.total),
                'status': order.status,
                'payment_status': order.payment_status,
                'created_at': order.created_at.isoformat() if order.created_at else None
            })
        
        # Get user addresses
        addresses = user.addresses.filter_by(is_active=True).all()
        
        addresses_data = []
        for address in addresses:
            addresses_data.append({
                'id': address.id,
                'address_type': address.address_type,
                'full_name': address.full_name,
                'street_address': address.street_address,
                'city': address.city,
                'state': address.state,
                'postal_code': address.postal_code,
                'country': address.country,
                'phone': address.phone,
                'is_default': address.is_default
            })
        
        user_data = {
            'id': user.id,
            'email': user.email,
            'username': user.username,
            'first_name': user.first_name,
            'last_name': user.last_name,
            'full_name': user.get_full_name(),
            'avatar_url': user.avatar_url,
            'phone': user.phone,
            'is_admin': user.is_admin,
            'is_staff': user.is_staff,
            'is_active': user.is_active,
            'email_verified': user.email_verified,
            'email_verified_at': user.email_verified_at.isoformat() if user.email_verified_at else None,
            'phone_verified': user.phone_verified,
            'two_factor_enabled': user.two_factor_enabled,
            'newsletter_subscribed': user.newsletter_subscribed,
            'language': user.language,
            'currency': user.currency,
            'timezone': user.timezone,
            'account_balance': float(user.account_balance),
            'loyalty_points': user.loyalty_points,
            'failed_login_attempts': user.failed_login_attempts,
            'locked_until': user.locked_until.isoformat() if user.locked_until else None,
            'created_at': user.created_at.isoformat() if user.created_at else None,
            'last_login': user.last_login.isoformat() if user.last_login else None,
            'statistics': {
                'order_count': order_count,
                'total_spent': float(total_spent),
                'cart_items': cart_items,
                'wishlist_items': wishlist_items,
                'average_order_value': float(total_spent / order_count) if order_count > 0 else 0
            },
            'recent_orders': recent_orders_data,
            'addresses': addresses_data
        }
        
        return jsonify({'user': user_data}), 200
        
    except Exception as e:
        current_app.logger.error(f"Get user detail error: {e}")
        return jsonify({'error': 'Failed to fetch user details'}), 500

@bp.route('/users/<int:user_id>/toggle-admin', methods=['PUT'])
@jwt_required()
@admin_required
@csrf.exempt
def toggle_admin(user_id, current_user=None):
    """Toggle admin status (admin)"""
    try:
        if user_id == current_user.id:
            return jsonify({'error': 'Cannot modify your own admin status'}), 400
        
        user = User.query.get_or_404(user_id)
        new_status = not user.is_admin
        user.is_admin = new_status
        
        # If making admin, also make them staff
        if new_status and not user.is_staff:
            user.is_staff = True
        
        db.session.commit()
        
        return jsonify({
            'message': f'User admin status updated to {new_status}',
            'is_admin': new_status,
            'is_staff': user.is_staff
        }), 200
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Toggle admin error: {e}")
        return jsonify({'error': 'Failed to update admin status'}), 500

@bp.route('/users/<int:user_id>/toggle-staff', methods=['PUT'])
@jwt_required()
@admin_required
@csrf.exempt
def toggle_staff(user_id, current_user=None):
    """Toggle staff status (admin)"""
    try:
        if user_id == current_user.id:
            return jsonify({'error': 'Cannot modify your own staff status'}), 400
        
        user = User.query.get_or_404(user_id)
        new_status = not user.is_staff
        user.is_staff = new_status
        db.session.commit()
        
        return jsonify({
            'message': f'User staff status updated to {new_status}',
            'is_staff': new_status
        }), 200
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Toggle staff error: {e}")
        return jsonify({'error': 'Failed to update staff status'}), 500

@bp.route('/users/<int:user_id>/toggle-active', methods=['PUT'])
@jwt_required()
@admin_required
@csrf.exempt
def toggle_active(user_id, current_user=None):
    """Toggle user active status (admin)"""
    try:
        if user_id == current_user.id:
            return jsonify({'error': 'Cannot deactivate your own account'}), 400
        
        user = User.query.get_or_404(user_id)
        new_status = not user.is_active
        user.is_active = new_status
        
        # If deactivating, also invalidate all tokens
        if not new_status:
            user.increment_token_version()
            user.clear_refresh_token()
        
        db.session.commit()
        
        return jsonify({
            'message': f'User active status updated to {new_status}',
            'is_active': new_status
        }), 200
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Toggle active error: {e}")
        return jsonify({'error': 'Failed to update active status'}), 500

@bp.route('/users/<int:user_id>/reset-password', methods=['POST'])
@jwt_required()
@admin_required
@csrf.exempt
def admin_reset_password(user_id, current_user=None):
    """Admin reset user password"""
    try:
        user = User.query.get_or_404(user_id)
        data = request.get_json()
        
        new_password = data.get('new_password')
        confirm_password = data.get('confirm_password')
        
        if not new_password or not confirm_password:
            return jsonify({'error': 'New password and confirmation required'}), 400
        
        if new_password != confirm_password:
            return jsonify({'error': 'Passwords do not match'}), 400
        
        try:
            user.set_password(new_password)
            user.increment_token_version()  # Invalidate all existing tokens
            user.reset_failed_logins()  # Reset any failed login attempts
            user.updated_at = datetime.utcnow()
            
            db.session.commit()
            
            # Send notification to user
            try:
                from ..email.templates import send_password_changed_notification
                send_password_changed_notification(user.email, user.first_name)
            except Exception as e:
                current_app.logger.error(f"Failed to send password change notification: {e}")
            
            return jsonify({'message': 'Password reset successfully'}), 200
            
        except ValueError as e:
            return jsonify({'error': str(e)}), 400
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Admin reset password error: {e}")
        return jsonify({'error': 'Failed to reset password'}), 500

@bp.route('/analytics/sales', methods=['GET'])
@jwt_required()
@admin_required
def sales_analytics(current_user=None):
    """Get sales analytics data"""
    try:
        period = request.args.get('period', 'monthly') 
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        
        # Set date range based on period
        end = datetime.utcnow()
        
        if period == 'daily':
            start = end - timedelta(days=30)
            group_format = '%Y-%m-%d'
        elif period == 'weekly':
            start = end - timedelta(days=90)
            group_format = '%Y-%W'
        elif period == 'yearly':
            start = end - timedelta(days=365 * 3)
            group_format = '%Y'
        else:  # monthly
            start = end - timedelta(days=365)
            group_format = '%Y-%m'
        
        # Use custom dates if provided
        if start_date:
            try:
                start = datetime.fromisoformat(start_date.replace('Z', '+00:00'))
            except ValueError:
                pass
        
        if end_date:
            try:
                end = datetime.fromisoformat(end_date.replace('Z', '+00:00'))
            except ValueError:
                pass
        
        # Get sales data
        sales_data = db.session.query(
            func.date_format(Order.created_at, group_format).label('period'),
            func.count(Order.id).label('order_count'),
            func.sum(Order.total).label('revenue'),
            func.avg(Order.total).label('avg_order_value')
        ).filter(
            Order.created_at.between(start, end),
            Order.payment_status == 'paid'
        ).group_by('period').order_by('period').all()
        
        # Get top categories
        top_categories = db.session.query(
            Category.name,
            func.sum(OrderItem.quantity * OrderItem.product_price).label('revenue'),
            func.sum(OrderItem.quantity).label('quantity_sold')
        ).join(Product, Product.category_id == Category.id)\
         .join(OrderItem, OrderItem.product_id == Product.id)\
         .join(Order, Order.id == OrderItem.order_id)\
         .filter(
            Order.created_at.between(start, end),
            Order.payment_status == 'paid'
        ).group_by(Category.id).order_by(desc('revenue')).limit(10).all()
        
        # Get customer metrics
        new_customers = User.query.filter(
            User.created_at.between(start, end)
        ).count()
        
        returning_customers = db.session.query(
            func.count(distinct(Order.user_id))
        ).filter(
            Order.created_at.between(start, end),
            Order.payment_status == 'paid'
        ).scalar()
        
        analytics_data = {
            'period': period,
            'start_date': start.isoformat(),
            'end_date': end.isoformat(),
            'sales_trends': [
                {
                    'period': row.period,
                    'order_count': row.order_count or 0,
                    'revenue': float(row.revenue or 0),
                    'avg_order_value': float(row.avg_order_value or 0)
                }
                for row in sales_data
            ],
            'top_categories': [
                {
                    'name': row.name,
                    'revenue': float(row.revenue or 0),
                    'quantity_sold': row.quantity_sold or 0
                }
                for row in top_categories
            ],
            'customer_metrics': {
                'new_customers': new_customers,
                'returning_customers': returning_customers,
                'total_customers': new_customers + returning_customers
            }
        }
        
        return jsonify(analytics_data), 200
        
    except Exception as e:
        current_app.logger.error(f"Sales analytics error: {e}")
        return jsonify({'error': 'Failed to fetch analytics data'}), 500

@bp.route('/reports/generate', methods=['POST'])
@jwt_required()
@admin_required
@csrf.exempt
def generate_report(current_user=None):
    """Generate custom reports"""
    try:
        data = request.get_json()
        report_type = data.get('type', 'sales')
        start_date = data.get('start_date')
        end_date = data.get('end_date')
        
        if not start_date or not end_date:
            return jsonify({'error': 'Start date and end date required'}), 400
        
        try:
            start = datetime.fromisoformat(start_date.replace('Z', '+00:00'))
            end = datetime.fromisoformat(end_date.replace('Z', '+00:00'))
        except ValueError:
            return jsonify({'error': 'Invalid date format'}), 400
        
        if report_type == 'sales':
            # Generate sales report
            orders = Order.query.filter(
                Order.created_at.between(start, end)
            ).all()
            
            report_data = {
                'type': 'sales',
                'period': {
                    'start': start.isoformat(),
                    'end': end.isoformat()
                },
                'summary': {
                    'total_orders': len(orders),
                    'total_revenue': sum(order.total for order in orders),
                    'average_order_value': sum(order.total for order in orders) / len(orders) if orders else 0,
                    'paid_orders': len([o for o in orders if o.payment_status == 'paid']),
                    'pending_orders': len([o for o in orders if o.payment_status == 'pending'])
                },
                'orders': [
                    {
                        'order_number': order.order_number,
                        'customer_email': order.user.email,
                        'total': float(order.total),
                        'status': order.status,
                        'payment_status': order.payment_status,
                        'created_at': order.created_at.isoformat() if order.created_at else None
                    }
                    for order in orders
                ]
            }
            
            return jsonify(report_data), 200
        
        elif report_type == 'products':
            # Generate products report
            products = Product.query.filter(
                Product.created_at.between(start, end)
            ).all()
            
            report_data = {
                'type': 'products',
                'period': {
                    'start': start.isoformat(),
                    'end': end.isoformat()
                },
                'summary': {
                    'total_products': len(products),
                    'active_products': len([p for p in products if p.is_active]),
                    'out_of_stock': len([p for p in products if not p.in_stock]),
                    'featured_products': len([p for p in products if p.is_featured])
                },
                'products': [
                    {
                        'name': product.name,
                        'sku': product.sku,
                        'price': float(product.price),
                        'in_stock': product.in_stock,
                        'is_active': product.is_active,
                        'created_at': product.created_at.isoformat() if product.created_at else None
                    }
                    for product in products
                ]
            }
            
            return jsonify(report_data), 200
        
        else:
            return jsonify({'error': 'Invalid report type'}), 400
        
    except Exception as e:
        current_app.logger.error(f"Generate report error: {e}")
        return jsonify({'error': 'Failed to generate report'}), 500