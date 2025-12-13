from flask import jsonify, request, current_app, render_template_string, session
from flask_login import current_user, login_required
from datetime import datetime
from . import bp
from ..models import Product, Category, db
from ..email.templates import send_contact_email
import os

@bp.route('/')
def index():
    """API root endpoint"""
    return jsonify({
        'message': 'Welcome to  Scalable E-Commerce API',
        'version': '1.0.0',
        'status': 'online',
        'endpoints': {
            'auth': '/auth/*',
            'products': '/products/*',
            'cart': '/cart/*',
            'orders': '/orders/*',
            'admin': '/admin/*'
        }
    }), 200

@bp.route('/health')
def health_check():
    """Health check endpoint for monitoring"""
    try:
        # Test database connection
        db.session.execute('SELECT 1')
        db_status = 'connected'
    except Exception as e:
        db_status = f'error: {str(e)}'
    
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.utcnow().isoformat(),
        'service': 'onetime-scalable-api',
        'database': db_status,
        'environment': os.getenv('FLASK_ENV', 'development')
    }), 200

@bp.route('/contact', methods=['POST'])
def contact():
    """Handle contact form submissions"""
    data = request.get_json()
    
    required_fields = ['name', 'email', 'subject', 'message']
    for field in required_fields:
        if not data.get(field):
            return jsonify({'error': f'{field} is required'}), 400
    
    try:
        # Send email to admin
        email_body = f"""
        New Contact Form Submission:
        
        Name: {data['name']}
        Email: {data['email']}
        Subject: {data['subject']}
        
        Message:
        {data['message']}
        
        Timestamp: {datetime.utcnow().isoformat()}
        """
        
        send_contact_email(
            to_email=current_app.config['MAIL_DEFAULT_SENDER'],
            subject=f"Contact Form: {data['subject']}",
            body=email_body,
            from_email=data['email'],
            from_name=data['name']
        )
        
        return jsonify({'message': 'Message sent successfully'}), 200
    
    except Exception as e:
        return jsonify({'error': 'Failed to send message'}), 500

@bp.route('/subscribe', methods=['POST'])
def subscribe():
    """Handle newsletter subscriptions"""
    data = request.get_json()
    email = data.get('email')
    
    if not email:
        return jsonify({'error': 'Email is required'}), 400
    
    # In production, save to database
    # For now, just return success
    return jsonify({
        'message': 'Subscribed successfully',
        'email': email
    }), 200

@bp.route('/config')
def get_config():
    """Get frontend configuration"""
    return jsonify({
        'stripe_public_key': current_app.config.get('STRIPE_PUBLIC_KEY'),
        'frontend_url': current_app.config.get('FRONTEND_URL'),
        'max_cart_quantity': 10,
        'currencies': ['USD'],
        'languages': ['en'],
        'features': {
            'guest_checkout': True,
            'wishlist': True,
            'reviews': True,
            'newsletter': True
        }
    }), 200

@bp.route('/search/suggestions')
def search_suggestions():
    """Return search suggestions"""
    query = request.args.get('q', '')
    
    if not query or len(query) < 2:
        return jsonify({'suggestions': []}), 200
    
    # Search products
    products = Product.query.filter(
        db.or_(
            Product.name.ilike(f'%{query}%'),
            Product.description.ilike(f'%{query}%'),
            Product.brand.ilike(f'%{query}%')
        ),
        Product.is_active == True
    ).limit(5).all()
    
    # Search categories
    categories = Category.query.filter(
        Category.name.ilike(f'%{query}%'),
        Category.is_active == True
    ).limit(3).all()
    
    suggestions = []
    
    # Add category suggestions
    for category in categories:
        suggestions.append({
            'type': 'category',
            'id': category.id,
            'name': category.name,
            'slug': category.slug,
            'url': f'/products?category={category.id}'
        })
    
    # Add product suggestions
    for product in products:
        suggestions.append({
            'type': 'product',
            'id': product.id,
            'name': product.name,
            'price': product.discount_price or product.price,
            'image': product.main_image,
            'url': f'/products/{product.id}'
        })
    
    # Add popular search terms
    popular_terms = ['Gaming Laptop', 'Mechanical Keyboard', '4K Monitor', 'Gaming Mouse']
    for term in popular_terms:
        if query.lower() in term.lower():
            suggestions.append({
                'type': 'term',
                'name': term,
                'url': f'/products?search={term}'
            })
    
    return jsonify({'suggestions': suggestions}), 200

@bp.route('/banners')
def get_banners():
    """Get homepage banners"""
    banners = [
        {
            'id': 1,
            'title': 'Gaming Laptops Sale',
            'subtitle': 'Up to 30% off on selected models',
            'image': 'https://images.unsplash.com/photo-1603302576837-37561b2e2302',
            'link': '/products?category=laptops&on_sale=true',
            'color': 'bg-gradient-to-r from-purple-900 to-purple-700',
            'text_color': 'text-white'
        },
        {
            'id': 2,
            'title': 'Work From Home Setup',
            'subtitle': 'Complete your home office with our bundles',
            'image': 'https://images.unsplash.com/photo-1581094794329-c8112a89af12',
            'link': '/products?category=accessories',
            'color': 'bg-gradient-to-r from-blue-900 to-blue-700',
            'text_color': 'text-white'
        },
        {
            'id': 3,
            'title': 'New Arrivals',
            'subtitle': 'Check out the latest tech products',
            'image': 'https://images.unsplash.com/photo-1518709268805-4e9042af2176',
            'link': '/products?sort_by=created_at',
            'color': 'bg-gradient-to-r from-green-900 to-green-700',
            'text_color': 'text-white'
        }
    ]
    
    return jsonify({'banners': banners}), 200

@bp.route('/testimonials')
def get_testimonials():
    """Get customer testimonials"""
    testimonials = [
        {
            'id': 1,
            'name': 'Alex Johnson',
            'role': 'Game Developer',
            'content': 'The gaming PC I bought runs all my development tools and games flawlessly. Amazing performance!',
            'rating': 5,
            'avatar': 'https://randomuser.me/api/portraits/men/32.jpg'
        },
        {
            'id': 2,
            'name': 'Sarah Williams',
            'role': 'Graphic Designer',
            'content': 'Perfect workstation for my design work. The 4K monitor is stunning and colors are accurate.',
            'rating': 5,
            'avatar': 'https://randomuser.me/api/portraits/women/44.jpg'
        },
        {
            'id': 3,
            'name': 'Michael Chen',
            'role': 'IT Manager',
            'content': 'Bought 20 laptops for our team. Great bulk pricing and excellent after-sales support.',
            'rating': 5,
            'avatar': 'https://randomuser.me/api/portraits/men/67.jpg'
        },
        {
            'id': 4,
            'name': 'Emma Davis',
            'role': 'Video Editor',
            'content': 'Render times cut in half with the new workstation. Best investment for my business.',
            'rating': 5,
            'avatar': 'https://randomuser.me/api/portraits/women/68.jpg'
        }
    ]
    
    return jsonify({'testimonials': testimonials}), 200

@bp.route('/stats')
def get_stats():
    """Get website statistics"""
    # In production, these would be real stats
    return jsonify({
        'customers': 12458,
        'products': 342,
        'orders': 8954,
        'rating': 4.8
    }), 200

@bp.route('/currency/convert', methods=['POST'])
def convert_currency():
    """Convert currency (simplified - in production use real API)"""
    data = request.get_json()
    amount = data.get('amount', 0)
    from_currency = data.get('from', 'USD')
    to_currency = data.get('to', 'USD')
    
    # Simplified conversion rates
    rates = {
        'USD': 1.0,
        'EUR': 0.85,
        'GBP': 0.73,
        'CAD': 1.25,
        'AUD': 1.35,
        'JPY': 110.0
    }
    
    from_rate = rates.get(from_currency.upper(), 1.0)
    to_rate = rates.get(to_currency.upper(), 1.0)
    
    if from_rate and to_rate:
        converted = amount * (to_rate / from_rate)
        return jsonify({
            'amount': amount,
            'from': from_currency,
            'to': to_currency,
            'converted': round(converted, 2),
            'rate': round(to_rate / from_rate, 4)
        }), 200
    
    return jsonify({'error': 'Currency not supported'}), 400

@bp.route('/shipping/calculate', methods=['POST'])
def calculate_shipping():
    """Calculate shipping costs"""
    data = request.get_json()
    zip_code = data.get('zip_code', '')
    country = data.get('country', 'US')
    items = data.get('items', [])
    
    # Simplified shipping calculation
    total_weight = sum(item.get('weight', 1) * item.get('quantity', 1) for item in items)
    
    shipping_options = [
        {
            'id': 'standard',
            'name': 'Standard Shipping',
            'price': 5.99 + (total_weight * 0.5),
            'estimated_days': '5-7 business days',
            'carrier': 'USPS'
        },
        {
            'id': 'express',
            'name': 'Express Shipping',
            'price': 12.99 + (total_weight * 1.0),
            'estimated_days': '2-3 business days',
            'carrier': 'FedEx'
        },
        {
            'id': 'overnight',
            'name': 'Overnight Shipping',
            'price': 24.99 + (total_weight * 2.0),
            'estimated_days': 'Next business day',
            'carrier': 'UPS'
        }
    ]
    
    return jsonify({'options': shipping_options}), 200

@bp.route('/tax/calculate', methods=['POST'])
def calculate_tax():
    """Calculate tax based on location"""
    data = request.get_json()
    subtotal = data.get('subtotal', 0)
    zip_code = data.get('zip_code', '')
    country = data.get('country', 'US')
    state = data.get('state', '')
    
    # Simplified tax calculation
    # In production, use a tax API like TaxJar or Avalara
    
    tax_rates = {
        'CA': 0.0825,  
        'NY': 0.08875,  
        'TX': 0.0625, 
        'FL': 0.06,    
        'IL': 0.0625, 
    }
    
    if country == 'US' and state in tax_rates:
        tax_rate = tax_rates[state]
    else:
        tax_rate = 0.08  
    
    tax_amount = subtotal * tax_rate
    
    return jsonify({
        'subtotal': subtotal,
        'tax_rate': tax_rate,
        'tax_amount': round(tax_amount, 2),
        'total': subtotal + tax_amount,
        'location': {
            'country': country,
            'state': state,
            'zip_code': zip_code
        }
    }), 200

@bp.route('/validate/address', methods=['POST'])
def validate_address():
    """Validate shipping address (simplified)"""
    data = request.get_json()
    
    address = data.get('address', {})
    required_fields = ['street', 'city', 'state', 'zip_code', 'country']
    
    for field in required_fields:
        if not address.get(field):
            return jsonify({
                'valid': False,
                'error': f'{field} is required',
                'field': field
            }), 200
    
    #  use a real address validation API
    return jsonify({
        'valid': True,
        'normalized': address,
        'suggestions': []
    }), 200

@bp.route('/generate-invoice/<int:order_id>')
@login_required
def generate_invoice(order_id):
    """Generate invoice for order"""
    from ..models import Order
    from datetime import datetime
    
    order = Order.query.get_or_404(order_id)
    
    # Check if user owns the order or is admin
    if order.user_id != current_user.id and not current_user.is_admin:
        return jsonify({'error': 'Unauthorized'}), 403
    
    # Generate invoice HTML
    invoice_html = render_template_string('''
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <title>Invoice #{{ order.order_number }}</title>
        <style>
            body { font-family: Arial, sans-serif; margin: 40px; }
            .header { display: flex; justify-content: space-between; margin-bottom: 40px; }
            .company-info { text-align: right; }
            .invoice-title { font-size: 24px; font-weight: bold; margin-bottom: 20px; }
            .details { margin-bottom: 30px; }
            .details table { width: 100%; border-collapse: collapse; }
            .details td { padding: 8px; border-bottom: 1px solid #ddd; }
            .items { margin-bottom: 30px; }
            .items table { width: 100%; border-collapse: collapse; }
            .items th { text-align: left; padding: 12px; background: #f5f5f5; border-bottom: 2px solid #ddd; }
            .items td { padding: 12px; border-bottom: 1px solid #ddd; }
            .total { text-align: right; font-size: 18px; font-weight: bold; }
            .footer { margin-top: 50px; text-align: center; color: #666; font-size: 12px; }
        </style>
    </head>
    <body>
        <div class="header">
            <div>
                <h1>OneTime Scalable</h1>
                <p>123 Tech Street<br>Silicon Valley, CA 94000<br>support@onetime.com</p>
            </div>
            <div class="company-info">
                <h2>INVOICE</h2>
                <p>#{{ order.order_number }}</p>
                <p>Date: {{ order.created_at.strftime('%Y-%m-%d') }}</p>
            </div>
        </div>
        
        <div class="details">
            <table>
                <tr>
                    <td><strong>Bill To:</strong><br>
                        {{ order.billing_address.full_name }}<br>
                        {{ order.billing_address.street_address }}<br>
                        {{ order.billing_address.city }}, {{ order.billing_address.state }} {{ order.billing_address.postal_code }}<br>
                        {{ order.billing_address.country }}
                    </td>
                    <td><strong>Ship To:</strong><br>
                        {{ order.shipping_address.full_name }}<br>
                        {{ order.shipping_address.street_address }}<br>
                        {{ order.shipping_address.city }}, {{ order.shipping_address.state }} {{ order.shipping_address.postal_code }}<br>
                        {{ order.shipping_address.country }}
                    </td>
                </tr>
            </table>
        </div>
        
        <div class="items">
            <table>
                <thead>
                    <tr>
                        <th>Item</th>
                        <th>Price</th>
                        <th>Quantity</th>
                        <th>Total</th>
                    </tr>
                </thead>
                <tbody>
                    {% for item in order.items %}
                    <tr>
                        <td>{{ item.product_name }}</td>
                        <td>${{ "%.2f"|format(item.product_price) }}</td>
                        <td>{{ item.quantity }}</td>
                        <td>${{ "%.2f"|format(item.subtotal) }}</td>
                    </tr>
                    {% endfor %}
                </tbody>
            </table>
        </div>
        
        <div class="total">
            <p>Subtotal: ${{ "%.2f"|format(order.subtotal) }}</p>
            <p>Shipping: ${{ "%.2f"|format(order.shipping_cost) }}</p>
            <p>Tax: ${{ "%.2f"|format(order.tax) }}</p>
            <p><strong>Total: ${{ "%.2f"|format(order.total) }}</strong></p>
        </div>
        
        <div class="footer">
            <p>Thank you for your business!</p>
            <p>This is a computer-generated invoice. No signature required.</p>
        </div>
    </body>
    </html>
    ''', order=order)
    
    return jsonify({
        'invoice': invoice_html,
        'order_number': order.order_number,
        'date': order.created_at.isoformat()
    }), 200

@bp.route('/recently-viewed', methods=['GET', 'POST'])
@login_required
def recently_viewed():
    """Track and retrieve recently viewed products"""
    if request.method == 'POST':
        data = request.get_json()
        product_id = data.get('product_id')
        
        if not product_id:
            return jsonify({'error': 'Product ID is required'}), 400
        
        # In production, store in database
        # For now, use session
        viewed = session.get('recently_viewed', [])
        
        # Remove if already exists
        viewed = [pid for pid in viewed if pid != product_id]
        
        # Add to beginning
        viewed.insert(0, product_id)
        
        # Keep only last 10
        viewed = viewed[:10]
        
        session['recently_viewed'] = viewed
        
        return jsonify({'message': 'Product viewed'}), 200
    
    else:
        # GET - retrieve recently viewed
        viewed_ids = session.get('recently_viewed', [])
        
        if not viewed_ids:
            return jsonify({'products': []}), 200
        
        products = Product.query.filter(
            Product.id.in_(viewed_ids),
            Product.is_active == True
        ).all()
        
        # Sort by viewed order
        product_dict = {p.id: p for p in products}
        sorted_products = [product_dict[pid] for pid in viewed_ids if pid in product_dict]
        
        products_data = []
        for product in sorted_products:
            products_data.append({
                'id': product.id,
                'name': product.name,
                'price': product.discount_price or product.price,
                'image': product.main_image,
                'slug': product.slug,
                'in_stock': product.in_stock
            })
        
        return jsonify({'products': products_data}), 200

@bp.route('/notifications')
@login_required
def get_notifications():
    """Get user notifications"""
    # In production, fetch from database
    notifications = [
        {
            'id': 1,
            'type': 'order',
            'title': 'Order Shipped',
            'message': 'Your order #ORD-2023-1234 has been shipped',
            'read': False,
            'timestamp': '2023-10-15T10:30:00Z',
            'link': '/orders/1'
        },
        {
            'id': 2,
            'type': 'promotion',
            'title': 'Special Offer',
            'message': 'Get 20% off on gaming accessories',
            'read': True,
            'timestamp': '2023-10-14T14:20:00Z',
            'link': '/products?category=accessories'
        }
    ]
    
    unread_count = len([n for n in notifications if not n['read']])
    
    return jsonify({
        'notifications': notifications,
        'unread_count': unread_count
    }), 200

@bp.route('/legal/<document>')
def get_legal_document(document):
    """Get legal documents"""
    documents = {
        'terms': {
            'title': 'Terms of Service',
            'content': '''
            <h1>Terms of Service</h1>
            <p>Welcome to OneTime Scalable. By using our services, you agree to these terms...</p>
            '''
        },
        'privacy': {
            'title': 'Privacy Policy',
            'content': '''
            <h1>Privacy Policy</h1>
            <p>We value your privacy and are committed to protecting your personal information...</p>
            '''
        },
        'shipping': {
            'title': 'Shipping Policy',
            'content': '''
            <h1>Shipping Policy</h1>
            <p>We ship to most countries worldwide. Shipping times vary by location...</p>
            '''
        },
        'returns': {
            'title': 'Return Policy',
            'content': '''
            <h1>Return Policy</h1>
            <p>We offer a 30-day return policy for most items. Some restrictions apply...</p>
            '''
        }
    }
    
    if document not in documents:
        return jsonify({'error': 'Document not found'}), 404
    
    return jsonify(documents[document]), 200

@bp.route('/sitemap')
def get_sitemap():
    """Generate sitemap for SEO"""
    # Get all active products
    products = Product.query.filter_by(is_active=True).all()
    categories = Category.query.filter_by(is_active=True).all()
    
    urls = [
        {'loc': '/', 'priority': 1.0, 'changefreq': 'daily'},
        {'loc': '/products', 'priority': 0.9, 'changefreq': 'daily'},
        {'loc': '/cart', 'priority': 0.7, 'changefreq': 'weekly'},
        {'loc': '/login', 'priority': 0.5, 'changefreq': 'monthly'},
        {'loc': '/register', 'priority': 0.5, 'changefreq': 'monthly'},
    ]
    
    # Add category pages
    for category in categories:
        urls.append({
            'loc': f'/products?category={category.id}',
            'priority': 0.8,
            'changefreq': 'daily'
        })
    
    # Add product pages
    for product in products:
        urls.append({
            'loc': f'/products/{product.id}',
            'priority': 0.8,
            'changefreq': 'weekly',
            'lastmod': product.updated_at.isoformat() if product.updated_at else product.created_at.isoformat()
        })
    
    return jsonify({
        'urls': urls,
        'count': len(urls),
        'generated': datetime.utcnow().isoformat()
    }), 200