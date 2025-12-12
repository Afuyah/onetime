import json
import logging
from datetime import datetime, timedelta
from functools import wraps
from flask import request, jsonify, current_app
from flask_login import current_user
import requests
from ..models import db

logger = logging.getLogger(__name__)

def log_api_call(f):
    """Decorator to log API calls"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        start_time = datetime.utcnow()
        
        try:
            response = f(*args, **kwargs)
            
            # Log the API call
            log_data = {
                'timestamp': start_time.isoformat(),
                'method': request.method,
                'endpoint': request.path,
                'status_code': response[1] if isinstance(response, tuple) else 200,
                'duration_ms': (datetime.utcnow() - start_time).total_seconds() * 1000,
                'user_id': current_user.id if current_user.is_authenticated else None,
                'ip_address': request.remote_addr,
                'user_agent': request.user_agent.string[:200]
            }
            
            logger.info(f"API Call: {json.dumps(log_data)}")
            
            return response
            
        except Exception as e:
            logger.error(f"API Error: {str(e)}")
            raise
    
    return decorated_function

def validate_json(f):
    """Decorator to validate JSON request body"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not request.is_json:
            return jsonify({'error': 'Content-Type must be application/json'}), 400
        
        try:
            data = request.get_json()
            if data is None:
                return jsonify({'error': 'Invalid JSON'}), 400
            request.json_data = data
        except:
            return jsonify({'error': 'Invalid JSON'}), 400
        
        return f(*args, **kwargs)
    
    return decorated_function

def rate_limit(max_per_minute=60):
    """Simple rate limiting decorator"""
    def decorator(f):
        request_times = {}
        
        @wraps(f)
        def decorated_function(*args, **kwargs):
            ip = request.remote_addr
            current_time = datetime.utcnow()
            
            if ip in request_times:
                # Remove old timestamps
                request_times[ip] = [
                    t for t in request_times[ip] 
                    if current_time - t < timedelta(minutes=1)
                ]
                
                if len(request_times[ip]) >= max_per_minute:
                    return jsonify({
                        'error': 'Rate limit exceeded',
                        'retry_after': 60
                    }), 429
            
            # Add current timestamp
            if ip not in request_times:
                request_times[ip] = []
            request_times[ip].append(current_time)
            
            return f(*args, **kwargs)
        
        return decorated_function
    
    return decorator

def admin_required(f):
    """Decorator to require admin role"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            return jsonify({'error': 'Authentication required'}), 401
        
        if not current_user.is_admin:
            return jsonify({'error': 'Admin access required'}), 403
        
        return f(*args, **kwargs)
    
    return decorated_function

def cache_response(seconds=60):
    """Simple response caching decorator"""
    def decorator(f):
        cache = {}
        
        @wraps(f)
        def decorated_function(*args, **kwargs):
            cache_key = f"{request.path}?{request.query_string.decode()}"
            current_time = datetime.utcnow()
            
            if cache_key in cache:
                cached_data, timestamp = cache[cache_key]
                if current_time - timestamp < timedelta(seconds=seconds):
                    return jsonify(cached_data), 200
            
            response = f(*args, **kwargs)
            
            if isinstance(response, tuple):
                data, status = response
                if status == 200:
                    cache[cache_key] = (data, current_time)
            
            return response
        
        return decorated_function
    
    return decorator

def paginate_query(query, page=1, per_page=20):
    """Helper function to paginate SQLAlchemy query"""
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    
    return {
        'items': pagination.items,
        'pagination': {
            'page': page,
            'per_page': per_page,
            'total': pagination.total,
            'pages': pagination.pages,
            'has_next': pagination.has_next,
            'has_prev': pagination.has_prev
        }
    }

def format_error_response(error, status_code=400):
    """Format error response consistently"""
    if isinstance(error, str):
        return jsonify({'error': error}), status_code
    elif isinstance(error, dict):
        return jsonify(error), status_code
    else:
        return jsonify({'error': str(error)}), status_code

def send_email_notification(subject, message, recipient=None):
    """Send email notification"""
    if not recipient:
        recipient = current_app.config['MAIL_DEFAULT_SENDER']
    
    try:
        # In production, use Flask-Mail
        logger.info(f"Email sent to {recipient}: {subject}")
        return True
    except Exception as e:
        logger.error(f"Failed to send email: {str(e)}")
        return False

def validate_recaptcha(token):
    """Validate Google reCAPTCHA token"""
    if not current_app.config.get('RECAPTCHA_SECRET_KEY'):
        # If no reCAPTCHA configured, skip validation
        return True
    
    try:
        response = requests.post(
            'https://www.google.com/recaptcha/api/siteverify',
            data={
                'secret': current_app.config['RECAPTCHA_SECRET_KEY'],
                'response': token
            }
        )
        
        result = response.json()
        return result.get('success', False)
    
    except Exception as e:
        logger.error(f"reCAPTCHA validation failed: {str(e)}")
        return False

def generate_order_number():
    """Generate unique order number"""
    from datetime import datetime
    import secrets
    
    timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
    random_part = secrets.token_hex(3).upper()
    return f"ORD-{timestamp}-{random_part}"

def calculate_discount(original_price, discount_percentage):
    """Calculate discounted price"""
    if discount_percentage <= 0:
        return original_price
    
    discount_amount = original_price * (discount_percentage / 100)
    return original_price - discount_amount

def format_address(address_dict):
    """Format address dictionary into string"""
    parts = []
    
    if address_dict.get('full_name'):
        parts.append(address_dict['full_name'])
    
    if address_dict.get('street_address'):
        parts.append(address_dict['street_address'])
    
    if address_dict.get('apartment'):
        parts.append(f"Apartment: {address_dict['apartment']}")
    
    city_state = []
    if address_dict.get('city'):
        city_state.append(address_dict['city'])
    if address_dict.get('state'):
        city_state.append(address_dict['state'])
    if address_dict.get('postal_code'):
        city_state.append(address_dict['postal_code'])
    
    if city_state:
        parts.append(', '.join(city_state))
    
    if address_dict.get('country'):
        parts.append(address_dict['country'])
    
    return '\n'.join(parts)

def sanitize_input(text, max_length=1000):
    """Sanitize user input"""
    if not text:
        return text
    
    # Remove HTML tags
    import re
    text = re.sub(r'<[^>]*>', '', text)
    
    # Truncate to max length
    if len(text) > max_length:
        text = text[:max_length]
    
    return text.strip()

def get_client_ip():
    """Get client IP address"""
    if request.headers.get('X-Forwarded-For'):
        ip = request.headers.get('X-Forwarded-For').split(',')[0]
    else:
        ip = request.remote_addr
    return ip

def log_activity(activity_type, description, user_id=None, metadata=None):
    """Log user activity"""
    from ..models import ActivityLog
    
    try:
        if not user_id and current_user.is_authenticated:
            user_id = current_user.id
        
        log = ActivityLog(
            user_id=user_id,
            activity_type=activity_type,
            description=description,
            ip_address=get_client_ip(),
            user_agent=request.user_agent.string[:200],
            metadata=metadata or {}
        )
        
        db.session.add(log)
        db.session.commit()
        
        logger.info(f"Activity logged: {activity_type} - {description}")
        
    except Exception as e:
        logger.error(f"Failed to log activity: {str(e)}")
        db.session.rollback()

def backup_database():
    """Create database backup"""
    import shutil
    from datetime import datetime
    
    try:
        db_path = current_app.config['SQLALCHEMY_DATABASE_URI'].split('///')[1]
        backup_path = f"{db_path}.backup.{datetime.now().strftime('%Y%m%d%H%M%S')}"
        
        shutil.copy2(db_path, backup_path)
        
        logger.info(f"Database backup created: {backup_path}")
        return backup_path
    
    except Exception as e:
        logger.error(f"Failed to backup database: {str(e)}")
        return None