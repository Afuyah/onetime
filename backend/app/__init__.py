from flask import Flask, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect
from flask_migrate import Migrate
from flask_mail import Mail
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from config import config
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Initialize extensions
db = SQLAlchemy()
login_manager = LoginManager()
csrf = CSRFProtect()
migrate = Migrate()
mail = Mail()
jwt = JWTManager()

def create_app(config_name='default'):
    """Application factory pattern for creating Flask app instances."""
    
    # Determine config based on environment
    config_name = os.environ.get('FLASK_CONFIG', config_name)
    
    app = Flask(__name__)
    app.config.from_object(config[config_name])
        
    # Initialize extensions with app
    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    migrate.init_app(app, db)
    mail.init_app(app)
    jwt.init_app(app)
    
    # CORS for React frontend
    CORS(app, resources={r"/*": {"origins": app.config['FRONTEND_URL']}}, 
         supports_credentials=True)
    
    # Login manager configuration (for admin panel if needed)
    login_manager.login_view = 'auth.login'
    login_manager.login_message = 'Please log in to access this page.'
    login_manager.login_message_category = 'info'
    login_manager.session_protection = "strong"

    from .models import User

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))
    
    # JWT Configuration
    @jwt.user_lookup_loader
    def user_lookup_callback(_jwt_header, jwt_data):
        """Callback to load user from JWT token"""
        identity = jwt_data["sub"]
        return User.query.get(identity)
    
    @jwt.user_identity_loader
    def user_identity_lookup(user):
        """Callback to get user identity for JWT token"""
        return user.id
    
    @jwt.expired_token_loader
    def expired_token_callback(jwt_header, jwt_data):
        """Handle expired tokens"""
        return jsonify({
            'error': 'token_expired',
            'message': 'The token has expired. Please log in again.'
        }), 401
    
    @jwt.invalid_token_loader
    def invalid_token_callback(error):
        """Handle invalid tokens"""
        return jsonify({
            'error': 'invalid_token',
            'message': 'Signature verification failed.'
        }), 401
    
    @jwt.unauthorized_loader
    def missing_token_callback(error):
        """Handle missing tokens"""
        return jsonify({
            'error': 'authorization_required',
            'message': 'Request does not contain an access token.'
        }), 401
    
    @jwt.needs_fresh_token_loader
    def token_not_fresh_callback(jwt_header, jwt_data):
        """Handle non-fresh tokens when fresh required"""
        return jsonify({
            'error': 'fresh_token_required',
            'message': 'A fresh token is required.'
        }), 401
    
    @jwt.revoked_token_loader
    def revoked_token_callback(jwt_header, jwt_data):
        """Handle revoked tokens"""
        return jsonify({
            'error': 'token_revoked',
            'message': 'The token has been revoked.'
        }), 401
    
    # Additional claims in JWT
    @jwt.additional_claims_loader
    def add_claims_to_access_token(user):
        """Add custom claims to JWT tokens"""
        return {
            'is_admin': user.is_admin,
            'username': user.username,
            'email': user.email
        }
    
    # Register blueprints
    from .main import bp as main_bp
    from .auth import bp as auth_bp
    from .products import bp as products_bp
    from .cart import bp as cart_bp
    from .orders import bp as orders_bp
    from .admin import bp as admin_bp
    
    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp, url_prefix='/auth')
    app.register_blueprint(products_bp, url_prefix='/products')
    app.register_blueprint(cart_bp, url_prefix='/cart')
    app.register_blueprint(orders_bp, url_prefix='/orders')
    app.register_blueprint(admin_bp, url_prefix='/admin')
    
    # Error handlers
    @app.errorhandler(404)
    def not_found(error):
        return jsonify({'error': 'Not found'}), 404
    
    @app.errorhandler(500)
    def internal_error(error):
        app.logger.error(f'Server Error: {error}', exc_info=True)
        return jsonify({'error': 'Internal server error'}), 500
    
    @app.errorhandler(422)
    def unprocessable_entity(error):
        return jsonify({
            'error': 'Unprocessable Entity',
            'message': 'The request was well-formed but contains semantic errors.'
        }), 422
    
    # Health check endpoint
    @app.route('/health')
    def health_check():
        from datetime import datetime
        try:
            # Test database connection
            db.session.execute('SELECT 1')
            db_status = 'connected'
        except Exception as e:
            db_status = f'error: {str(e)}'
        
        return jsonify({
            'status': 'healthy',
            'timestamp': datetime.utcnow().isoformat(),
            'database': db_status,
            'environment': config_name
        }), 200
    
    return app