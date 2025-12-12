from flask import jsonify, request
from flask_login import login_required, current_user
from . import bp
from ..models import Order, Product, User
from app import db, csrf
from functools import wraps

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            return jsonify({'error': 'Admin access required'}), 403
        return f(*args, **kwargs)
    return decorated_function

@bp.route('/dashboard', methods=['GET'])
@login_required
@admin_required
def dashboard():
    """Admin dashboard statistics"""
    # Total counts
    total_orders = Order.query.count()
    total_users = User.query.count()
    total_products = Product.query.count()
    
    # Recent orders
    recent_orders = Order.query.order_by(Order.created_at.desc()).limit(10).all()
    
    # Sales summary (last 30 days)
    from datetime import datetime, timedelta
    thirty_days_ago = datetime.utcnow() - timedelta(days=30)
    
    recent_sales = Order.query.filter(Order.created_at >= thirty_days_ago).all()
    total_revenue = sum(order.total for order in recent_sales)
    total_sales = len(recent_sales)
    
    orders_data = []
    for order in recent_orders:
        user = order.user
        orders_data.append({
            'id': order.id,
            'order_number': order.order_number,
            'customer': f"{user.first_name} {user.last_name}" if user.first_name else user.email,
            'total': order.total,
            'status': order.status,
            'created_at': order.created_at.isoformat()
        })
    
    return jsonify({
        'stats': {
            'total_orders': total_orders,
            'total_users': total_users,
            'total_products': total_products,
            'recent_sales': total_sales,
            'recent_revenue': total_revenue
        },
        'recent_orders': orders_data
    }), 200

@bp.route('/orders', methods=['GET'])
@login_required
@admin_required
def admin_orders():
    """Get all orders (admin)"""
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    status = request.args.get('status')
    search = request.args.get('search')
    
    query = Order.query
    
    # Filter by status
    if status:
        query = query.filter_by(status=status)
    
    # Search by order number or customer
    if search:
        query = query.filter(
            db.or_(
                Order.order_number.ilike(f'%{search}%'),
                Order.user.has(User.email.ilike(f'%{search}%'))
            )
        )
    
    # Sort
    query = query.order_by(Order.created_at.desc())
    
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
                'name': f"{user.first_name} {user.last_name}" if user.first_name else user.email
            },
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

@bp.route('/orders/<int:order_id>', methods=['PUT'])
@login_required
@admin_required
@csrf.exempt
def update_order(order_id):
    """Update order status (admin)"""
    order = Order.query.get_or_404(order_id)
    data = request.get_json()
    
    if 'status' in data:
        old_status = order.status
        order.status = data['status']
        
        # Update timestamp
        order.updated_at = datetime.utcnow()
        
        db.session.commit()
        
        # Send status update email
        from ..email.templates import send_order_status_update
        send_order_status_update(order.user.email, order, data['status'])
    
    if 'payment_status' in data:
        order.payment_status = data['payment_status']
        db.session.commit()
    
    return jsonify({'message': 'Order updated successfully'}), 200

@bp.route('/products', methods=['POST'])
@login_required
@admin_required
@csrf.exempt
def create_product():
    """Create new product (admin)"""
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
        description=data.get('description'),
        price=data['price'],
        discount_price=data.get('discount_price'),
        category_id=data['category_id'],
        brand=data.get('brand'),
        model=data.get('model'),
        specifications=data.get('specifications', {}),
        main_image=data.get('main_image'),
        images=data.get('images', []),
        in_stock=data.get('in_stock', True),
        is_featured=data.get('is_featured', False),
        is_active=data.get('is_active', True)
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
            'price': product.price
        }
    }), 201

@bp.route('/products/<int:product_id>', methods=['PUT'])
@login_required
@admin_required
@csrf.exempt
def update_product(product_id):
    """Update product (admin)"""
    product = Product.query.get_or_404(product_id)
    data = request.get_json()
    
    updatable_fields = [
        'name', 'description', 'price', 'discount_price',
        'category_id', 'brand', 'model', 'specifications',
        'main_image', 'images', 'in_stock', 'is_featured', 'is_active'
    ]
    
    for field in updatable_fields:
        if field in data:
            setattr(product, field, data[field])
    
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
    
    db.session.commit()
    
    return jsonify({'message': 'Product updated successfully'}), 200

@bp.route('/products/<int:product_id>', methods=['DELETE'])
@login_required
@admin_required
def delete_product(product_id):
    """Delete product (admin)"""
    product = Product.query.get_or_404(product_id)
    
    # Soft delete by marking as inactive
    product.is_active = False
    db.session.commit()
    
    return jsonify({'message': 'Product deleted successfully'}), 200

@bp.route('/users', methods=['GET'])
@login_required
@admin_required
def get_users():
    """Get all users (admin)"""
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    search = request.args.get('search')
    
    query = User.query
    
    if search:
        query = query.filter(
            db.or_(
                User.email.ilike(f'%{search}%'),
                User.username.ilike(f'%{search}%'),
                User.first_name.ilike(f'%{search}%'),
                User.last_name.ilike(f'%{search}%')
            )
        )
    
    query = query.order_by(User.created_at.desc())
    
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    users = pagination.items
    
    users_data = []
    for user in users:
        users_data.append({
            'id': user.id,
            'email': user.email,
            'username': user.username,
            'first_name': user.first_name,
            'last_name': user.last_name,
            'is_admin': user.is_admin,
            'is_active': user.is_active,
            'order_count': len(user.orders),
            'created_at': user.created_at.isoformat()
        })
    
    return jsonify({
        'users': users_data,
        'pagination': {
            'page': page,
            'per_page': per_page,
            'total': pagination.total,
            'pages': pagination.pages
        }
    }), 200

@bp.route('/users/<int:user_id>/toggle-admin', methods=['PUT'])
@login_required
@admin_required
@csrf.exempt
def toggle_admin(user_id):
    """Toggle admin status (admin)"""
    if user_id == current_user.id:
        return jsonify({'error': 'Cannot modify your own admin status'}), 400
    
    user = User.query.get_or_404(user_id)
    user.is_admin = not user.is_admin
    db.session.commit()
    
    return jsonify({
        'message': f'User admin status updated to {user.is_admin}',
        'is_admin': user.is_admin
    }), 200

@bp.route('/users/<int:user_id>/toggle-active', methods=['PUT'])
@login_required
@admin_required
@csrf.exempt
def toggle_active(user_id):
    """Toggle user active status (admin)"""
    if user_id == current_user.id:
        return jsonify({'error': 'Cannot deactivate your own account'}), 400
    
    user = User.query.get_or_404(user_id)
    user.is_active = not user.is_active
    db.session.commit()
    
    return jsonify({
        'message': f'User active status updated to {user.is_active}',
        'is_active': user.is_active
    }), 200