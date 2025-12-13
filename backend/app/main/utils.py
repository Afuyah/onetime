import json
import logging
import re
import shutil
import secrets
from datetime import datetime, timedelta
from functools import wraps
from flask import request, jsonify, current_app
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request, get_jwt
import requests
from sqlalchemy import func
from ..models import db, User

logger = logging.getLogger(__name__)

def log_api_call(f):
    """Decorator to log API calls with JWT support"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        start_time = datetime.utcnow()
        
        try:
            # Get user ID from JWT if available
            user_id = None
            try:
                verify_jwt_in_request(optional=True)
                user_id = get_jwt_identity()
            except:
                pass
            
            response = f(*args, **kwargs)
            
            # Log the API call
            log_data = {
                'timestamp': start_time.isoformat(),
                'method': request.method,
                'endpoint': request.path,
                'status_code': response[1] if isinstance(response, tuple) else 200,
                'duration_ms': round((datetime.utcnow() - start_time).total_seconds() * 1000, 2),
                'user_id': user_id,
                'ip_address': get_client_ip(),
                'user_agent': request.user_agent.string[:200] if request.user_agent else None,
                'query_params': dict(request.args) if request.args else None
            }
            
            logger.info(f"API Call: {json.dumps(log_data, default=str)}")
            
            return response
            
        except Exception as e:
            logger.error(f"API Error: {str(e)}", exc_info=True)
            raise
    
    return decorated_function

def validate_json(f):
    """Decorator to validate JSON request body with schema validation"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not request.is_json:
            return jsonify({'error': 'Content-Type must be application/json'}), 400
        
        try:
            data = request.get_json()
            if data is None:
                return jsonify({'error': 'Invalid JSON'}), 400
            
            # Store parsed JSON in request for later use
            request.json_data = data
            
            # Basic JSON schema validation
            if isinstance(data, dict) and 'data' in data:
                # Handle JSON:API format
                request.json_data = data['data']
            
        except Exception as e:
            logger.error(f"JSON parsing error: {str(e)}")
            return jsonify({'error': 'Invalid JSON format'}), 400
        
        return f(*args, **kwargs)
    
    return decorated_function

def validate_schema(schema_class):
    """Decorator to validate request data against a schema"""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            data = request.get_json()
            if not data:
                return jsonify({'error': 'No data provided'}), 400
            
            schema = schema_class()
            errors = schema.validate(data)
            
            if errors:
                return jsonify({
                    'error': 'Validation failed',
                    'errors': errors
                }), 400
            
            # Store validated data
            request.validated_data = schema.load(data)
            
            return f(*args, **kwargs)
        
        return decorated_function
    
    return decorator

def rate_limit(max_per_minute=60, by_user=True):
    """Enhanced rate limiting decorator with Redis support option"""
    def decorator(f):
        # In-memory store for rate limiting (use Redis in production)
        request_times = {}
        
        @wraps(f)
        def decorated_function(*args, **kwargs):
            # Determine identifier (IP or user ID)
            if by_user:
                try:
                    verify_jwt_in_request(optional=True)
                    identifier = get_jwt_identity() or get_client_ip()
                except:
                    identifier = get_client_ip()
            else:
                identifier = get_client_ip()
            
            current_time = datetime.utcnow()
            
            if identifier in request_times:
                # Remove old timestamps
                request_times[identifier] = [
                    t for t in request_times[identifier] 
                    if current_time - t < timedelta(minutes=1)
                ]
                
                if len(request_times[identifier]) >= max_per_minute:
                    retry_after = 60 - (current_time - request_times[identifier][0]).seconds
                    return jsonify({
                        'error': 'Rate limit exceeded',
                        'retry_after': retry_after,
                        'limit': max_per_minute,
                        'period': 'minute'
                    }), 429
            
            # Add current timestamp
            if identifier not in request_times:
                request_times[identifier] = []
            request_times[identifier].append(current_time)
            
            # Clean old entries periodically
            if len(request_times) > 1000:
                # Keep only recent entries
                cutoff = current_time - timedelta(minutes=5)
                request_times = {
                    k: [t for t in v if t > cutoff]
                    for k, v in request_times.items()
                    if any(t > cutoff for t in v)
                }
            
            return f(*args, **kwargs)
        
        return decorated_function
    
    return decorator

def jwt_required_with_claims(required_claims=None):
    """Decorator to require JWT with specific claims"""
    def decorator(f):
        @wraps(f)
        @jwt_required()
        def decorated_function(*args, **kwargs):
            if required_claims:
                current_claims = get_jwt()
                for claim, value in required_claims.items():
                    if current_claims.get(claim) != value:
                        return jsonify({
                            'error': 'Insufficient permissions',
                            'required_claim': {claim: value},
                            'actual_claim': {claim: current_claims.get(claim)}
                        }), 403
            
            return f(*args, **kwargs)
        
        return decorated_function
    
    return decorator

def admin_required_jwt(f):
    """Decorator to require admin role using JWT"""
    @wraps(f)
    @jwt_required()
    def decorated_function(*args, **kwargs):
        current_user_id = get_jwt_identity()
        user = User.query.get(current_user_id)
        
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        if not user.is_admin and not user.is_staff:
            return jsonify({'error': 'Admin access required'}), 403
        
        # Check if user is active
        if not user.is_active:
            return jsonify({'error': 'Account is deactivated'}), 403
        
        return f(*args, **kwargs)
    
    return decorated_function

def staff_or_admin_required(f):
    """Decorator to require staff or admin role"""
    @wraps(f)
    @jwt_required()
    def decorated_function(*args, **kwargs):
        current_user_id = get_jwt_identity()
        user = User.query.get(current_user_id)
        
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        if not (user.is_admin or user.is_staff):
            return jsonify({'error': 'Staff or admin access required'}), 403
        
        if not user.is_active:
            return jsonify({'error': 'Account is deactivated'}), 403
        
        return f(*args, **kwargs)
    
    return decorated_function

def cache_response(seconds=60, vary_by_user=False):
    """Enhanced response caching decorator"""
    def decorator(f):
        cache = {}
        
        @wraps(f)
        def decorated_function(*args, **kwargs):
            # Build cache key
            cache_key_parts = [request.path]
            
            # Include query parameters
            if request.args:
                cache_key_parts.append(f"?{request.query_string.decode()}")
            
            # Include user-specific cache if needed
            if vary_by_user:
                try:
                    verify_jwt_in_request(optional=True)
                    user_id = get_jwt_identity()
                    if user_id:
                        cache_key_parts.append(f"|user:{user_id}")
                except:
                    pass
            
            cache_key = "".join(cache_key_parts)
            current_time = datetime.utcnow()
            
            # Check cache
            if cache_key in cache:
                cached_data, timestamp, headers = cache[cache_key]
                if current_time - timestamp < timedelta(seconds=seconds):
                    response = jsonify(cached_data)
                    if headers:
                        for key, value in headers.items():
                            response.headers[key] = value
                    return response, 200
            
            # Execute function
            response = f(*args, **kwargs)
            
            if isinstance(response, tuple):
                data, status = response[:2]
                headers = response[2] if len(response) > 2 else {}
                
                if status == 200:
                    # Cache the response
                    cache[cache_key] = (data, current_time, headers)
                    
                    # Add cache headers to response
                    response_obj = jsonify(data)
                    response_obj.headers['X-Cache'] = 'MISS'
                    response_obj.headers['Cache-Control'] = f'public, max-age={seconds}'
                    
                    for key, value in headers.items():
                        response_obj.headers[key] = value
                    
                    return response_obj, status
                
                return response
            
            return response
        
        return decorated_function
    
    return decorator

def paginate_query(query, page=1, per_page=20, model=None):
    """Enhanced pagination helper with metadata"""
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    
    result = {
        'items': pagination.items,
        'pagination': {
            'page': page,
            'per_page': per_page,
            'total': pagination.total,
            'pages': pagination.pages,
            'has_next': pagination.has_next,
            'has_prev': pagination.has_prev,
            'next_page': page + 1 if pagination.has_next else None,
            'prev_page': page - 1 if pagination.has_prev else None
        }
    }
    
    # Add serialized items if model has to_dict method
    if model and hasattr(model, 'to_dict'):
        result['items'] = [item.to_dict() for item in pagination.items]
    
    return result

def format_error_response(error, status_code=400, details=None):
    """Format error response consistently with error codes"""
    if isinstance(error, dict):
        error_response = error
    elif isinstance(error, str):
        error_response = {'error': error}
    else:
        error_response = {'error': str(error)}
    
    # Add error code based on status
    error_codes = {
        400: 'BAD_REQUEST',
        401: 'UNAUTHORIZED',
        403: 'FORBIDDEN',
        404: 'NOT_FOUND',
        429: 'RATE_LIMITED',
        500: 'INTERNAL_ERROR'
    }
    
    error_response['code'] = error_codes.get(status_code, 'UNKNOWN_ERROR')
    error_response['status'] = status_code
    
    if details:
        error_response['details'] = details
    
    # Add request ID if available
    if hasattr(request, 'request_id'):
        error_response['request_id'] = request.request_id
    
    return jsonify(error_response), status_code

def send_email_notification(subject, message, recipient=None, template=None, context=None):
    """Send email notification with template support"""
    if not recipient:
        recipient = current_app.config['MAIL_DEFAULT_SENDER']
    
    try:
        if template and hasattr(current_app, 'template_env'):
            # Render template if available
            template_obj = current_app.template_env.get_template(template)
            html_body = template_obj.render(**(context or {}))
            message = html_body
        
        # In production, use Flask-Mail or SendGrid
        logger.info(f"Email prepared for {recipient}: {subject}")
        return True
    except Exception as e:
        logger.error(f"Failed to prepare email: {str(e)}")
        return False

def validate_recaptcha(token, action=None):
    """Validate Google reCAPTCHA v3 token"""
    if not current_app.config.get('RECAPTCHA_SECRET_KEY'):
        # If no reCAPTCHA configured, skip validation in development
        if current_app.config.get('DEBUG'):
            return {'success': True, 'score': 0.9}
        return {'success': False, 'error': 'reCAPTCHA not configured'}
    
    try:
        response = requests.post(
            'https://www.google.com/recaptcha/api/siteverify',
            data={
                'secret': current_app.config['RECAPTCHA_SECRET_KEY'],
                'response': token,
                'remoteip': get_client_ip()
            },
            timeout=5
        )
        
        result = response.json()
        
        # Check action if specified
        if action and result.get('action') != action:
            result['success'] = False
            result['error'] = f'Invalid action: expected {action}, got {result.get("action")}'
        
        # Check score threshold (0.5 is typical)
        if result.get('score', 0) < 0.5:
            result['success'] = False
            result['error'] = f'Low reCAPTCHA score: {result.get("score")}'
        
        return result
    
    except requests.exceptions.Timeout:
        logger.error("reCAPTCHA validation timeout")
        return {'success': False, 'error': 'reCAPTCHA validation timeout'}
    except Exception as e:
        logger.error(f"reCAPTCHA validation failed: {str(e)}")
        return {'success': False, 'error': str(e)}

def generate_order_number(prefix='ORD'):
    """Generate unique order number with configurable prefix"""
    timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
    random_part = secrets.token_hex(3).upper()
    return f"{prefix}-{timestamp}-{random_part}"

def generate_invoice_number(order_number):
    """Generate invoice number from order number"""
    return order_number.replace('ORD', 'INV')

def calculate_discount(original_price, discount_percentage, max_discount=None):
    """Calculate discounted price with maximum discount limit"""
    if discount_percentage <= 0:
        return original_price
    
    discount_amount = original_price * (discount_percentage / 100)
    
    if max_discount and discount_amount > max_discount:
        discount_amount = max_discount
    
    final_price = original_price - discount_amount
    
    # Ensure price doesn't go below 0
    return max(final_price, 0)

def format_address(address_dict, html=False):
    """Format address dictionary into string with HTML option"""
    if not address_dict:
        return ""
    
    parts = []
    
    if address_dict.get('full_name'):
        parts.append(address_dict['full_name'])
    
    if address_dict.get('company'):
        parts.append(address_dict['company'])
    
    if address_dict.get('street_address'):
        parts.append(address_dict['street_address'])
    
    if address_dict.get('apartment'):
        parts.append(f"Apartment/Suite: {address_dict['apartment']}")
    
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
    
    if html:
        return '<br>'.join(parts)
    
    return '\n'.join(parts)

def sanitize_input(text, max_length=1000, allowed_tags=None):
    """Sanitize user input with optional allowed HTML tags"""
    if not text:
        return text
    
    # Remove script tags and event handlers
    text = re.sub(r'<script[^>]*>.*?</script>', '', text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r'on\w+\s*=\s*"[^"]*"', '', text)
    text = re.sub(r"on\w+\s*=\s*'[^']*'", '', text)
    
    if allowed_tags:
        # Allow specific tags
        import bleach
        text = bleach.clean(text, tags=allowed_tags, strip=True)
    else:
        # Remove all HTML tags
        text = re.sub(r'<[^>]*>', '', text)
    
    # Truncate to max length
    if len(text) > max_length:
        text = text[:max_length] + '...'
    
    return text.strip()

def get_client_ip():
    """Get client IP address with proxy support"""
    if request.headers.get('X-Forwarded-For'):
        # Get the first IP in the X-Forwarded-For header
        ip = request.headers.get('X-Forwarded-For').split(',')[0].strip()
    elif request.headers.get('X-Real-IP'):
        ip = request.headers.get('X-Real-IP')
    else:
        ip = request.remote_addr
    
    return ip

def audit_log(action, resource_type, resource_id, changes=None, user_id=None):
    """Create audit log entry for important actions"""
    return log_activity(
        activity_type='audit',
        description=f"{action} {resource_type} {resource_id}",
        user_id=user_id,
        metadata={
            'action': action,
            'resource_type': resource_type,
            'resource_id': resource_id,
            'changes': changes or {},
            'timestamp': datetime.utcnow().isoformat()
        }
    )

def backup_database(backup_dir=None):
    """Create database backup with timestamp"""
    try:
        db_uri = current_app.config['SQLALCHEMY_DATABASE_URI']
        
        if db_uri.startswith('sqlite:///'):
            db_path = db_uri.split('///')[1]
            
            if not backup_dir:
                backup_dir = current_app.config.get('BACKUP_DIR', '.')
            
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            backup_filename = f"backup_{timestamp}.db"
            backup_path = f"{backup_dir}/{backup_filename}"
            
            shutil.copy2(db_path, backup_path)
            
            logger.info(f"Database backup created: {backup_path}")
            return backup_path
        
        elif db_uri.startswith('postgresql://'):
            # PostgreSQL backup using pg_dump
            import subprocess
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            backup_filename = f"backup_{timestamp}.sql"
            
            if not backup_dir:
                backup_dir = current_app.config.get('BACKUP_DIR', '.')
            
            backup_path = f"{backup_dir}/{backup_filename}"
            
            # Extract connection details
            # This is simplified - in production use proper connection parsing
            subprocess.run([
                'pg_dump', db_uri,
                '-f', backup_path
            ], check=True)
            
            logger.info(f"PostgreSQL backup created: {backup_path}")
            return backup_path
        
        else:
            logger.warning(f"Database backup not supported for URI: {db_uri}")
            return None
    
    except Exception as e:
        logger.error(f"Failed to backup database: {str(e)}")
        return None

def validate_credit_card(card_number, card_type=None):
    """Validate credit card number using Luhn algorithm"""
    # Remove non-digits
    card_number = re.sub(r'\D', '', card_number)
    
    if not card_number or len(card_number) < 13 or len(card_number) > 19:
        return False
    
    # Luhn algorithm
    total = 0
    reverse_digits = card_number[::-1]
    
    for i, digit in enumerate(reverse_digits):
        n = int(digit)
        if i % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    
    if total % 10 != 0:
        return False
    
    # Optional: Validate card type prefix
    if card_type:
        prefixes = {
            'visa': ['4'],
            'mastercard': ['51', '52', '53', '54', '55'],
            'amex': ['34', '37'],
            'discover': ['6011', '65'],
            'diners': ['300', '301', '302', '303', '304', '305', '36', '38']
        }
        
        if card_type.lower() in prefixes:
            card_prefixes = prefixes[card_type.lower()]
            if not any(card_number.startswith(prefix) for prefix in card_prefixes):
                return False
    
    return True

def format_currency(amount, currency='USD', locale='en_US'):
    """Format currency amount"""
    try:
        # Simple formatting
        if currency == 'USD':
            return f"${amount:,.2f}"
        elif currency == 'EUR':
            return f"€{amount:,.2f}"
        elif currency == 'GBP':
            return f"£{amount:,.2f}"
        else:
            return f"{amount:,.2f} {currency}"
    except:
        return str(amount)

def generate_api_key(length=32):
    """Generate secure API key"""
    return secrets.token_urlsafe(length)

def validate_email(email):
    """Validate email format"""
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return bool(re.match(pattern, email))

def validate_phone(phone, country='KNY'):
    """Validate phone number format"""
    # Remove all non-digit characters
    digits = re.sub(r'\D', '', phone)
    
    if country == 'KNY':
        # US phone numbers: 10 digits
        return len(digits) == 10
    else:
        # International: at least 8 digits, at most 15
        return 8 <= len(digits) <= 15

def get_pagination_links(endpoint, pagination, **kwargs):
    """Generate pagination links for API responses"""
    base_url = request.host_url.rstrip('/')
    
    links = {
        'self': f"{base_url}{endpoint}?page={pagination['page']}&per_page={pagination['per_page']}",
        'first': f"{base_url}{endpoint}?page=1&per_page={pagination['per_page']}",
        'last': f"{base_url}{endpoint}?page={pagination['pages']}&per_page={pagination['per_page']}"
    }
    
    if pagination['has_next']:
        links['next'] = f"{base_url}{endpoint}?page={pagination['page'] + 1}&per_page={pagination['per_page']}"
    
    if pagination['has_prev']:
        links['prev'] = f"{base_url}{endpoint}?page={pagination['page'] - 1}&per_page={pagination['per_page']}"
    
    # Add any additional query parameters
    for key, value in kwargs.items():
        if value is not None:
            for link_key in links:
                links[link_key] += f"&{key}={value}"
    
    return links



def validate_address(address_data: Dict) -> Dict:
    """
    Validate shipping/billing address with comprehensive checks
    
    Args:
        address_data: Dictionary containing address fields
    
    Returns:
        Dictionary with validation results
    """
    if not isinstance(address_data, dict):
        return ValidationResult(
            valid=False,
            errors=['Invalid address data format']
        ).to_dict()
    
    errors = []
    warnings = []
    normalized = {}
    
    # Required fields
    required_fields = ['full_name', 'street_address', 'city', 'postal_code', 'country']
    for field in required_fields:
        if not address_data.get(field):
            errors.append(f'{field.replace("_", " ").title()} is required')
    
    if errors:
        return ValidationResult(valid=False, errors=errors).to_dict()
    
    # 1. Full Name Validation
    full_name = address_data.get('full_name', '').strip()
    if len(full_name) < 2:
        errors.append('Full name must be at least 2 characters')
    elif len(full_name) > 100:
        errors.append('Full name must be less than 100 characters')
    else:
        normalized['full_name'] = full_name
    
    # 2. Street Address Validation
    street_address = address_data.get('street_address', '').strip()
    if len(street_address) < 5:
        errors.append('Street address must be at least 5 characters')
    elif len(street_address) > 200:
        errors.append('Street address must be less than 200 characters')
    else:
        normalized['street_address'] = street_address
    
    # 3. City Validation
    city = address_data.get('city', '').strip()
    if len(city) < 2:
        errors.append('City must be at least 2 characters')
    elif len(city) > 100:
        errors.append('City must be less than 100 characters')
    else:
        # Capitalize city name
        normalized['city'] = city.title()
    
    # 4. Postal Code Validation
    postal_code = address_data.get('postal_code', '').strip().upper()
    country = address_data.get('country', '').strip().upper()
    
    postal_code_valid, postal_code_error = validate_postal_code(postal_code, country)
    if not postal_code_valid:
        errors.append(postal_code_error)
    else:
        normalized['postal_code'] = postal_code
    
    # 5. Country Validation
    country = address_data.get('country', '').strip().upper()
    country_valid, country_name = validate_country(country)
    if not country_valid:
        errors.append(f'Invalid country: {country}')
    else:
        normalized['country'] = country
        normalized['country_name'] = country_name
    
        
    # Check if address appears to be commercial/residential
    if not errors:
        address_type = classify_address_type(street_address)
        if address_type == 'commercial':
            warnings.append('Address appears to be commercial. Some carriers may have restrictions.')
        normalized['address_type'] = address_type
    
    # Validate address format for specific countries
    if not errors and country in ['US', 'CA', 'GB', 'AU']:
        format_valid, format_error = validate_address_format(normalized, country)
        if not format_valid:
            warnings.append(format_error)
    
    return ValidationResult(
        valid=len(errors) == 0,
        errors=errors,
        warnings=warnings,
        normalized_data=normalized
    ).to_dict()





class RequestIdMiddleware:
    """Middleware to add request ID to each request"""
    def __init__(self, app):
        self.app = app
    
    def __call__(self, environ, start_response):
        import uuid
        request_id = str(uuid.uuid4())
        environ['HTTP_X_REQUEST_ID'] = request_id
        
        def custom_start_response(status, headers, exc_info=None):
            headers.append(('X-Request-ID', request_id))
            return start_response(status, headers, exc_info)
        
        return self.app(environ, custom_start_response)