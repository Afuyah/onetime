from flask import jsonify, request
from flask_login import login_required, current_user
from . import bp
from ..models import Product, Category,  Wishlist
from app import db
from sqlalchemy import or_
import math

@bp.route('/', methods=['GET'])
def get_products():
    """Get products with filtering and pagination"""
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 12, type=int)
    category = request.args.get('category')
    search = request.args.get('search')
    min_price = request.args.get('min_price', type=float)
    max_price = request.args.get('max_price', type=float)
    sort_by = request.args.get('sort_by', 'created_at')
    sort_order = request.args.get('sort_order', 'desc')
    
    query = Product.query.filter_by(is_active=True)
    
    # Filter by category
    if category:
        query = query.filter_by(category_id=category)
    
    # Search
    if search:
        search_term = f"%{search}%"
        query = query.filter(
            or_(
                Product.name.ilike(search_term),
                Product.description.ilike(search_term),
                Product.brand.ilike(search_term),
                Product.model.ilike(search_term)
            )
        )
    
    # Price range
    if min_price is not None:
        query = query.filter(Product.price >= min_price)
    if max_price is not None:
        query = query.filter(Product.price <= max_price)
    
    # Sorting
    if sort_by == 'price':
        if sort_order == 'asc':
            query = query.order_by(Product.price.asc())
        else:
            query = query.order_by(Product.price.desc())
    elif sort_by == 'name':
        if sort_order == 'asc':
            query = query.order_by(Product.name.asc())
        else:
            query = query.order_by(Product.name.desc())
    else:  # default: newest first
        query = query.order_by(Product.created_at.desc())
    
    # Pagination
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    products = pagination.items
    
    # Check wishlist status for logged-in users
    wishlist_items = []
    if current_user.is_authenticated:
        wishlist_items = Wishlist.query.filter_by(user_id=current_user.id).all()
        wishlist_product_ids = [item.product_id for item in wishlist_items]
    
    products_data = []
    for product in products:
        product_data = {
            'id': product.id,
            'sku': product.sku,
            'name': product.name,
            'slug': product.slug,
            'description': product.description,
            'price': product.price,
            'discount_price': product.discount_price,
            'final_price': product.discount_price or product.price,
            'brand': product.brand,
            'model': product.model,
            'category_id': product.category_id,
            'main_image': product.main_image,
            'images': product.images or [],
            'specifications': product.specifications or {},
            'in_stock': product.in_stock,
            'is_featured': product.is_featured,
            'created_at': product.created_at.isoformat()
        }
        
        # Add wishlist status
        if current_user.is_authenticated:
            product_data['in_wishlist'] = product.id in wishlist_product_ids
        
        products_data.append(product_data)
    
    return jsonify({
        'products': products_data,
        'pagination': {
            'page': page,
            'per_page': per_page,
            'total': pagination.total,
            'pages': pagination.pages,
            'has_next': pagination.has_next,
            'has_prev': pagination.has_prev
        }
    }), 200

@bp.route('/<int:product_id>', methods=['GET'])
def get_product(product_id):
    """Get single product by ID"""
    product = Product.query.get_or_404(product_id)
    
    if not product.is_active:
        return jsonify({'error': 'Product not available'}), 404
    
    # Check wishlist status
    in_wishlist = False
    if current_user.is_authenticated:
        wishlist_item = Wishlist.query.filter_by(
            user_id=current_user.id,
            product_id=product.id
        ).first()
        in_wishlist = wishlist_item is not None
    
    product_data = {
        'id': product.id,
        'sku': product.sku,
        'name': product.name,
        'slug': product.slug,
        'description': product.description,
        'price': product.price,
        'discount_price': product.discount_price,
        'final_price': product.discount_price or product.price,
        'brand': product.brand,
        'model': product.model,
        'category': {
            'id': product.category.id,
            'name': product.category.name,
            'slug': product.category.slug
        },
        'main_image': product.main_image,
        'images': product.images or [],
        'specifications': product.specifications or {},
        'in_stock': product.in_stock,
        'is_featured': product.is_featured,
        'created_at': product.created_at.isoformat(),
        'in_wishlist': in_wishlist
    }
    
    # Get related products
    related_products = Product.query.filter_by(
        category_id=product.category_id
    ).filter(
        Product.id != product.id,
        Product.is_active == True
    ).limit(4).all()
    
    related_data = []
    for related in related_products:
        related_data.append({
            'id': related.id,
            'name': related.name,
            'slug': related.slug,
            'price': related.price,
            'discount_price': related.discount_price,
            'final_price': related.discount_price or related.price,
            'main_image': related.main_image
        })
    
    return jsonify({
        'product': product_data,
        'related_products': related_data
    }), 200

@bp.route('/categories', methods=['GET'])
def get_categories():
    """Get all categories"""
    categories = Category.query.filter_by(is_active=True).all()
    
    categories_data = []
    for category in categories:
        categories_data.append({
            'id': category.id,
            'name': category.name,
            'slug': category.slug,
            'description': category.description,
            'parent_id': category.parent_id,
            'product_count': len(category.products)
        })
    
    return jsonify({'categories': categories_data}), 200

@bp.route('/featured', methods=['GET'])
def get_featured_products():
    """Get featured products"""
    products = Product.query.filter_by(
        is_featured=True,
        is_active=True,
        in_stock=True
    ).order_by(db.func.random()).limit(8).all()
    
    products_data = []
    for product in products:
        products_data.append({
            'id': product.id,
            'name': product.name,
            'slug': product.slug,
            'price': product.price,
            'discount_price': product.discount_price,
            'final_price': product.discount_price or product.price,
            'main_image': product.main_image,
            'brand': product.brand
        })
    
    return jsonify({'products': products_data}), 200

@bp.route('/<int:product_id>/wishlist', methods=['POST'])
@login_required
def toggle_wishlist(product_id):
    """Add/remove product from wishlist"""
    product = Product.query.get_or_404(product_id)
    
    # Check if already in wishlist
    wishlist_item = Wishlist.query.filter_by(
        user_id=current_user.id,
        product_id=product.id
    ).first()
    
    if wishlist_item:
        # Remove from wishlist
        db.session.delete(wishlist_item)
        action = 'removed'
    else:
        # Add to wishlist
        wishlist_item = Wishlist(
            user_id=current_user.id,
            product_id=product.id
        )
        db.session.add(wishlist_item)
        action = 'added'
    
    db.session.commit()
    
    return jsonify({
        'message': f'Product {action} from wishlist',
        'in_wishlist': action == 'added'
    }), 200

@bp.route('/wishlist', methods=['GET'])
@login_required
def get_wishlist():
    """Get user's wishlist"""
    wishlist_items = Wishlist.query.filter_by(user_id=current_user.id).all()
    
    products_data = []
    for item in wishlist_items:
        product = item.product
        if product.is_active:
            products_data.append({
                'id': product.id,
                'name': product.name,
                'slug': product.slug,
                'price': product.price,
                'discount_price': product.discount_price,
                'final_price': product.discount_price or product.price,
                'main_image': product.main_image,
                'brand': product.brand,
                'in_stock': product.in_stock,
                'added_at': item.added_at.isoformat()
            })
    
    return jsonify({'products': products_data}), 200