from flask import jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from . import bp
from ..models import CartItem, Product
from app import csrf, db

@bp.route('/', methods=['GET'])
@jwt_required()
def get_cart():
    """Get user's cart items"""
    current_user_id = get_jwt_identity()
    cart_items = CartItem.query.filter_by(user_id=current_user_id).all()
    
    cart_data = []
    subtotal = 0
    
    for item in cart_items:
        product = item.product
        if product and product.is_active:
            item_price = product.discount_price or product.price
            item_subtotal = item_price * item.quantity
            
            cart_data.append({
                'id': item.id,
                'product_id': product.id,
                'name': product.name,
                'slug': product.slug,
                'sku': product.sku,
                'price': product.price,
                'discount_price': product.discount_price,
                'final_price': item_price,
                'main_image': product.main_image,
                'quantity': item.quantity,
                'subtotal': item_subtotal,
                'in_stock': product.in_stock,
                'stock_quantity': product.stock_quantity if hasattr(product, 'stock_quantity') else None,
                'max_quantity': min(10, product.stock_quantity) if hasattr(product, 'stock_quantity') and product.stock_quantity else 10
            })
            
            subtotal += item_subtotal
    
    # Get user's currency preference from user model (you may need to fetch user)
    from ..models import User
    user = User.query.get(current_user_id)
    currency = user.currency if user else 'USD'
    
    return jsonify({
        'items': cart_data,
        'summary': {
            'subtotal': subtotal,
            'shipping': 0,  # Will be calculated at checkout
            'tax': 0,       # Will be calculated at checkout
            'total': subtotal
        },
        'currency': currency,
        'item_count': len(cart_data)
    }), 200

@bp.route('/add', methods=['POST'])
@jwt_required()
@csrf.exempt
def add_to_cart():
    """Add item to cart"""
    current_user_id = get_jwt_identity()
    data = request.get_json()
    product_id = data.get('product_id')
    quantity = data.get('quantity', 1)
    
    if not product_id:
        return jsonify({'error': 'Product ID is required'}), 400
    
    try:
        product_id = int(product_id)
        quantity = int(quantity)
    except ValueError:
        return jsonify({'error': 'Invalid product ID or quantity'}), 400
    
    product = Product.query.get_or_404(product_id)
    
    if not product.is_active:
        return jsonify({'error': 'Product is not available'}), 400
    
    # Check stock availability
    if not product.in_stock:
        return jsonify({'error': 'Product is out of stock'}), 400
    
    if hasattr(product, 'stock_quantity') and product.stock_quantity is not None:
        if product.stock_quantity <= 0:
            return jsonify({'error': 'Product is out of stock'}), 400
    
    # Check if item already in cart
    cart_item = CartItem.query.filter_by(
        user_id=current_user_id,
        product_id=product_id
    ).first()
    
    if cart_item:
        # Calculate new total quantity
        new_quantity = cart_item.quantity + quantity
        
        # Check stock limits
        max_quantity = 10  # Default max
        if hasattr(product, 'stock_quantity') and product.stock_quantity is not None:
            max_quantity = min(10, product.stock_quantity)
        
        if new_quantity > max_quantity:
            return jsonify({
                'error': f'Maximum quantity is {max_quantity}',
                'max_quantity': max_quantity,
                'current_quantity': cart_item.quantity
            }), 400
        
        # Update quantity
        cart_item.quantity = new_quantity
        action = 'updated'
    else:
        # Add new item
        cart_item = CartItem(
            user_id=current_user_id,
            product_id=product_id,
            quantity=quantity
        )
        db.session.add(cart_item)
        action = 'added'
    
    db.session.commit()
    
    # Get updated cart summary
    cart_count = CartItem.query.filter_by(user_id=current_user_id).count()
    cart_items = CartItem.query.filter_by(user_id=current_user_id).all()
    total_items = sum(item.quantity for item in cart_items)
    
    return jsonify({
        'message': f'Product {action} to cart',
        'cart_count': cart_count,
        'total_items': total_items,
        'item': {
            'id': cart_item.id,
            'product_id': product.id,
            'name': product.name,
            'quantity': cart_item.quantity,
            'price': product.discount_price or product.price,
            'image': product.main_image
        }
    }), 200

@bp.route('/update/<int:item_id>', methods=['PUT'])
@jwt_required()
@csrf.exempt
def update_cart_item(item_id):
    """Update cart item quantity"""
    current_user_id = get_jwt_identity()
    data = request.get_json()
    quantity = data.get('quantity')
    
    if not quantity or quantity < 1:
        return jsonify({'error': 'Invalid quantity'}), 400
    
    try:
        quantity = int(quantity)
    except ValueError:
        return jsonify({'error': 'Quantity must be a number'}), 400
    
    cart_item = CartItem.query.get_or_404(item_id)
    
    # Check ownership
    if cart_item.user_id != current_user_id:
        return jsonify({'error': 'Unauthorized'}), 403
    
    product = cart_item.product
    
    # Check product availability
    if not product or not product.is_active:
        return jsonify({'error': 'Product is not available'}), 400
    
    if not product.in_stock:
        return jsonify({'error': 'Product is out of stock'}), 400
    
    # Check stock limits
    max_quantity = 10  # Default max
    if hasattr(product, 'stock_quantity') and product.stock_quantity is not None:
        max_quantity = min(10, product.stock_quantity)
    
    if quantity > max_quantity:
        return jsonify({
            'error': f'Maximum quantity is {max_quantity}',
            'max_quantity': max_quantity
        }), 400
    
    cart_item.quantity = quantity
    db.session.commit()
    
    # Recalculate totals
    item_price = product.discount_price or product.price
    item_subtotal = item_price * quantity
    
    # Get updated cart summary
    cart_items = CartItem.query.filter_by(user_id=current_user_id).all()
    total_items = sum(item.quantity for item in cart_items)
    subtotal = sum((item.product.discount_price or item.product.price) * item.quantity 
                  for item in cart_items if item.product)
    
    return jsonify({
        'message': 'Cart updated',
        'item_subtotal': item_subtotal,
        'total_items': total_items,
        'subtotal': subtotal,
        'item': {
            'id': cart_item.id,
            'product_id': product.id,
            'quantity': quantity,
            'price': item_price,
            'subtotal': item_subtotal
        }
    }), 200

@bp.route('/remove/<int:item_id>', methods=['DELETE'])
@jwt_required()
def remove_cart_item(item_id):
    """Remove item from cart"""
    current_user_id = get_jwt_identity()
    cart_item = CartItem.query.get_or_404(item_id)
    
    # Check ownership
    if cart_item.user_id != current_user_id:
        return jsonify({'error': 'Unauthorized'}), 403
    
    product_name = cart_item.product.name if cart_item.product else "Item"
    
    db.session.delete(cart_item)
    db.session.commit()
    
    # Get updated cart count
    cart_count = CartItem.query.filter_by(user_id=current_user_id).count()
    cart_items = CartItem.query.filter_by(user_id=current_user_id).all()
    total_items = sum(item.quantity for item in cart_items)
    
    return jsonify({
        'message': f'{product_name} removed from cart',
        'cart_count': cart_count,
        'total_items': total_items
    }), 200

@bp.route('/clear', methods=['DELETE'])
@jwt_required()
def clear_cart():
    """Clear all items from cart"""
    current_user_id = get_jwt_identity()
    
    # Get count before clearing
    cart_items = CartItem.query.filter_by(user_id=current_user_id).all()
    items_count = len(cart_items)
    
    if items_count == 0:
        return jsonify({'message': 'Cart is already empty'}), 200
    
    # Delete all items
    CartItem.query.filter_by(user_id=current_user_id).delete()
    db.session.commit()
    
    return jsonify({
        'message': f'Cart cleared ({items_count} items removed)',
        'cart_count': 0,
        'total_items': 0
    }), 200

@bp.route('/count', methods=['GET'])
@jwt_required()
def get_cart_count():
    """Get cart item count"""
    current_user_id = get_jwt_identity()
    count = CartItem.query.filter_by(user_id=current_user_id).count()
    cart_items = CartItem.query.filter_by(user_id=current_user_id).all()
    total_items = sum(item.quantity for item in cart_items)
    
    return jsonify({
        'count': count,
        'total_items': total_items
    }), 200

@bp.route('/bulk-update', methods=['PUT'])
@jwt_required()
@csrf.exempt
def bulk_update_cart():
    """Update multiple cart items at once"""
    current_user_id = get_jwt_identity()
    data = request.get_json()
    updates = data.get('updates', [])
    
    if not updates or not isinstance(updates, list):
        return jsonify({'error': 'Updates list is required'}), 400
    
    results = []
    errors = []
    
    for update in updates:
        item_id = update.get('item_id')
        quantity = update.get('quantity')
        
        if not item_id or quantity is None:
            errors.append({'item_id': item_id, 'error': 'Missing item_id or quantity'})
            continue
        
        try:
            cart_item = CartItem.query.get(item_id)
            
            # Check ownership
            if not cart_item or cart_item.user_id != current_user_id:
                errors.append({'item_id': item_id, 'error': 'Unauthorized or item not found'})
                continue
            
            product = cart_item.product
            
            # Check product availability
            if not product or not product.is_active or not product.in_stock:
                errors.append({'item_id': item_id, 'error': 'Product not available'})
                continue
            
            # Validate quantity
            if quantity < 0:
                errors.append({'item_id': item_id, 'error': 'Quantity cannot be negative'})
                continue
            
            if quantity == 0:
                # Remove item if quantity is 0
                db.session.delete(cart_item)
                results.append({
                    'item_id': item_id,
                    'action': 'removed',
                    'quantity': 0
                })
                continue
            
            # Check stock limits
            max_quantity = 10
            if hasattr(product, 'stock_quantity') and product.stock_quantity is not None:
                max_quantity = min(10, product.stock_quantity)
            
            if quantity > max_quantity:
                errors.append({
                    'item_id': item_id,
                    'error': f'Maximum quantity is {max_quantity}',
                    'max_quantity': max_quantity
                })
                continue
            
            # Update quantity
            cart_item.quantity = quantity
            results.append({
                'item_id': item_id,
                'action': 'updated',
                'quantity': quantity
            })
            
        except Exception as e:
            errors.append({'item_id': item_id, 'error': str(e)})
    
    if errors and not results:
        return jsonify({'errors': errors}), 400
    
    db.session.commit()
    
    # Get updated cart summary
    cart_items = CartItem.query.filter_by(user_id=current_user_id).all()
    total_items = sum(item.quantity for item in cart_items)
    subtotal = sum((item.product.discount_price or item.product.price) * item.quantity 
                  for item in cart_items if item.product)
    
    return jsonify({
        'message': 'Cart updated',
        'results': results,
        'errors': errors if errors else None,
        'summary': {
            'total_items': total_items,
            'subtotal': subtotal
        }
    }), 200

@bp.route('/move-to-wishlist/<int:item_id>', methods=['POST'])
@jwt_required()
def move_to_wishlist(item_id):
    """Move cart item to wishlist"""
    current_user_id = get_jwt_identity()
    cart_item = CartItem.query.get_or_404(item_id)
    
    # Check ownership
    if cart_item.user_id != current_user_id:
        return jsonify({'error': 'Unauthorized'}), 403
    
    product = cart_item.product
    
    # Check if already in wishlist
    from ..models import Wishlist
    existing_wishlist_item = Wishlist.query.filter_by(
        user_id=current_user_id,
        product_id=product.id
    ).first()
    
    if existing_wishlist_item:
        # Already in wishlist, just remove from cart
        db.session.delete(cart_item)
        db.session.commit()
        
        return jsonify({
            'message': 'Item already in wishlist, removed from cart',
            'in_wishlist': True
        }), 200
    
    # Add to wishlist
    wishlist_item = Wishlist(
        user_id=current_user_id,
        product_id=product.id
    )
    db.session.add(wishlist_item)
    
    # Remove from cart
    db.session.delete(cart_item)
    db.session.commit()
    
    return jsonify({
        'message': 'Item moved to wishlist',
        'in_wishlist': True
    }), 200

@bp.route('/validate', methods=['GET'])
@jwt_required()
def validate_cart():
    """Validate cart items (check stock, prices, etc.)"""
    current_user_id = get_jwt_identity()
    cart_items = CartItem.query.filter_by(user_id=current_user_id).all()
    
    validation_results = []
    warnings = []
    errors = []
    subtotal = 0
    valid_items = []
    
    for item in cart_items:
        product = item.product
        
        if not product:
            errors.append({
                'item_id': item.id,
                'error': 'Product not found',
                'action': 'remove'
            })
            continue
        
        item_data = {
            'id': item.id,
            'product_id': product.id,
            'name': product.name,
            'quantity': item.quantity,
            'price': product.price,
            'discount_price': product.discount_price
        }
        
        # Check product availability
        if not product.is_active:
            errors.append({
                'item_id': item.id,
                'error': 'Product is no longer available',
                'action': 'remove',
                'product': item_data
            })
            continue
        
        if not product.in_stock:
            errors.append({
                'item_id': item.id,
                'error': 'Product is out of stock',
                'action': 'remove',
                'product': item_data
            })
            continue
        
        # Check stock quantity
        if hasattr(product, 'stock_quantity') and product.stock_quantity is not None:
            if product.stock_quantity < item.quantity:
                warnings.append({
                    'item_id': item.id,
                    'warning': f'Only {product.stock_quantity} available in stock',
                    'max_quantity': product.stock_quantity,
                    'product': item_data
                })
                # Adjust quantity to available stock
                item.quantity = min(item.quantity, product.stock_quantity)
        
        # Check price changes
        item_price = product.discount_price or product.price
        item_subtotal = item_price * item.quantity
        subtotal += item_subtotal
        
        validation_results.append({
            'item_id': item.id,
            'valid': True,
            'price': item_price,
            'subtotal': item_subtotal,
            'product': item_data
        })
        
        valid_items.append(item)
    
    # Update database if there were quantity adjustments
    if warnings:
        db.session.commit()
    
    return jsonify({
        'valid': len(errors) == 0,
        'validation_results': validation_results,
        'warnings': warnings if warnings else None,
        'errors': errors if errors else None,
        'summary': {
            'total_items': sum(item.quantity for item in valid_items),
            'subtotal': subtotal,
            'valid_items': len(valid_items),
            'invalid_items': len(errors)
        }
    }), 200