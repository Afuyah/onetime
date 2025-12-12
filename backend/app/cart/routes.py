from flask import jsonify, request, session
from flask_login import login_required, current_user
from . import bp
from ..models import CartItem, Product
from app import csrf,db

@bp.route('/', methods=['GET'])
@login_required
def get_cart():
    """Get user's cart items"""
    cart_items = CartItem.query.filter_by(user_id=current_user.id).all()
    
    cart_data = []
    subtotal = 0
    
    for item in cart_items:
        product = item.product
        if product.is_active:
            item_price = product.discount_price or product.price
            item_subtotal = item_price * item.quantity
            
            cart_data.append({
                'id': item.id,
                'product_id': product.id,
                'name': product.name,
                'slug': product.slug,
                'price': product.price,
                'discount_price': product.discount_price,
                'final_price': item_price,
                'main_image': product.main_image,
                'quantity': item.quantity,
                'subtotal': item_subtotal,
                'in_stock': product.in_stock,
                'max_quantity': 10  # You can make this dynamic based on stock
            })
            
            subtotal += item_subtotal
    
    return jsonify({
        'items': cart_data,
        'summary': {
            'subtotal': subtotal,
            'shipping': 0,  # Will be calculated at checkout
            'tax': 0,       # Will be calculated at checkout
            'total': subtotal
        }
    }), 200

@bp.route('/add', methods=['POST'])
@login_required
@csrf.exempt
def add_to_cart():
    """Add item to cart"""
    data = request.get_json()
    product_id = data.get('product_id')
    quantity = data.get('quantity', 1)
    
    if not product_id:
        return jsonify({'error': 'Product ID is required'}), 400
    
    product = Product.query.get_or_404(product_id)
    
    if not product.is_active or not product.in_stock:
        return jsonify({'error': 'Product is not available'}), 400
    
    # Check if item already in cart
    cart_item = CartItem.query.filter_by(
        user_id=current_user.id,
        product_id=product_id
    ).first()
    
    if cart_item:
        # Update quantity
        cart_item.quantity += quantity
        if cart_item.quantity > 10:  # Max quantity per item
            cart_item.quantity = 10
    else:
        # Add new item
        cart_item = CartItem(
            user_id=current_user.id,
            product_id=product_id,
            quantity=quantity
        )
        db.session.add(cart_item)
    
    db.session.commit()
    
    # Get updated cart count
    cart_count = CartItem.query.filter_by(user_id=current_user.id).count()
    
    return jsonify({
        'message': 'Product added to cart',
        'cart_count': cart_count
    }), 200

@bp.route('/update/<int:item_id>', methods=['PUT'])
@login_required
@csrf.exempt
def update_cart_item(item_id):
    """Update cart item quantity"""
    data = request.get_json()
    quantity = data.get('quantity')
    
    if not quantity or quantity < 1:
        return jsonify({'error': 'Invalid quantity'}), 400
    
    cart_item = CartItem.query.get_or_404(item_id)
    
    # Check ownership
    if cart_item.user_id != current_user.id:
        return jsonify({'error': 'Unauthorized'}), 403
    
    # Check product availability
    if not cart_item.product.is_active or not cart_item.product.in_stock:
        return jsonify({'error': 'Product is not available'}), 400
    
    if quantity > 10:  # Max quantity
        quantity = 10
    
    cart_item.quantity = quantity
    db.session.commit()
    
    # Recalculate totals
    item_price = cart_item.product.discount_price or cart_item.product.price
    item_subtotal = item_price * quantity
    
    return jsonify({
        'message': 'Cart updated',
        'subtotal': item_subtotal
    }), 200

@bp.route('/remove/<int:item_id>', methods=['DELETE'])
@login_required
def remove_cart_item(item_id):
    """Remove item from cart"""
    cart_item = CartItem.query.get_or_404(item_id)
    
    # Check ownership
    if cart_item.user_id != current_user.id:
        return jsonify({'error': 'Unauthorized'}), 403
    
    db.session.delete(cart_item)
    db.session.commit()
    
    # Get updated cart count
    cart_count = CartItem.query.filter_by(user_id=current_user.id).count()
    
    return jsonify({
        'message': 'Item removed from cart',
        'cart_count': cart_count
    }), 200

@bp.route('/clear', methods=['DELETE'])
@login_required
def clear_cart():
    """Clear all items from cart"""
    CartItem.query.filter_by(user_id=current_user.id).delete()
    db.session.commit()
    
    return jsonify({'message': 'Cart cleared'}), 200

@bp.route('/count', methods=['GET'])
@login_required
def get_cart_count():
    """Get cart item count"""
    count = CartItem.query.filter_by(user_id=current_user.id).count()
    return jsonify({'count': count}), 200