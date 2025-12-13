from flask import jsonify, request, session
from flask_jwt_extended import (
    create_access_token, 
    create_refresh_token,
    jwt_required, 
    get_jwt_identity,
    get_jwt
)
from datetime import datetime, timedelta
from . import bp
from ..models import User
from ..email.templates import send_welcome_email, send_password_reset_email
#from .forms import LoginForm, RegisterForm, ForgotPasswordForm, ResetPasswordForm
from app import csrf,db
import json
import secrets

@bp.route('/register', methods=['POST'])
@csrf.exempt
def register():
    """Register a new user"""
    data = request.get_json()
    form = RegisterForm(data=data)
    
    if form.validate():
        # Check if user exists
        existing_user = User.query.filter_by(email=form.email.data).first()
        if existing_user:
            return jsonify({'error': 'Email already registered'}), 400
        
        # Create new user
        user = User(
            email=form.email.data,
            username=form.username.data,
            first_name=form.first_name.data,
            last_name=form.last_name.data,
            is_active=True
        )
        user.set_password(form.password.data)
        
        db.session.add(user)
        db.session.commit()
        
        # Create JWT tokens
        access_token = create_access_token(identity=user)
        refresh_token = create_refresh_token(identity=user)
        
        # Send welcome email
        try:
            send_welcome_email(user.email, user.first_name)
        except Exception as e:
            print(f"Failed to send welcome email: {e}")
            # Don't fail registration if email fails
        
        return jsonify({
            'message': 'Registration successful',
            'access_token': access_token,
            'refresh_token': refresh_token,
            'user': {
                'id': user.id,
                'email': user.email,
                'username': user.username,
                'first_name': user.first_name,
                'last_name': user.last_name,
                'is_admin': user.is_admin,
                'is_active': user.is_active
            }
        }), 201
    
    return jsonify({'errors': form.errors}), 400

@bp.route('/login', methods=['POST'])
@csrf.exempt
def login():
    """Log in a user"""
    data = request.get_json()
    form = LoginForm(data=data)
    
    if form.validate():
        user = User.query.filter_by(email=form.email.data).first()
        
        if user and user.check_password(form.password.data):
            if not user.is_active:
                return jsonify({'error': 'Account is deactivated'}), 403
            
            # Create JWT tokens
            access_token = create_access_token(identity=user)
            refresh_token = create_refresh_token(identity=user)
            
            # Update last login time
            user.last_login = datetime.utcnow()
            db.session.commit()
            
            return jsonify({
                'message': 'Login successful',
                'access_token': access_token,
                'refresh_token': refresh_token,
                'user': {
                    'id': user.id,
                    'email': user.email,
                    'username': user.username,
                    'first_name': user.first_name,
                    'last_name': user.last_name,
                    'is_admin': user.is_admin,
                    'is_active': user.is_active,
                    'last_login': user.last_login.isoformat() if user.last_login else None
                }
            }), 200
        
        return jsonify({'error': 'Invalid email or password'}), 401
    
    return jsonify({'errors': form.errors}), 400

@bp.route('/refresh', methods=['POST'])
@jwt_required(refresh=True)
def refresh():
    """Refresh access token using refresh token"""
    current_user = get_jwt_identity()
    user = User.query.get(current_user)
    
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    new_access_token = create_access_token(identity=user)
    
    return jsonify({
        'access_token': new_access_token,
        'message': 'Token refreshed successfully'
    }), 200

@bp.route('/logout', methods=['POST'])
@jwt_required()
def logout():
    """Log out the current user - client should discard tokens"""
    # With JWT, logout is handled client-side by discarding tokens
    # Optionally, you could add tokens to a blacklist here
    return jsonify({'message': 'Logged out successfully'}), 200

@bp.route('/profile', methods=['GET'])
@jwt_required()
def get_profile():
    """Get current user profile"""
    current_user_id = get_jwt_identity()
    user = User.query.get(current_user_id)
    
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    return jsonify({
        'user': {
            'id': user.id,
            'email': user.email,
            'username': user.username,
            'first_name': user.first_name,
            'last_name': user.last_name,
            'phone': user.phone,
            'is_admin': user.is_admin,
            'is_active': user.is_active,
            'created_at': user.created_at.isoformat(),
            'last_login': user.last_login.isoformat() if user.last_login else None
        }
    }), 200

@bp.route('/profile', methods=['PUT'])
@jwt_required()
def update_profile():
    """Update user profile"""
    current_user_id = get_jwt_identity()
    user = User.query.get(current_user_id)
    
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    data = request.get_json()
    
    # Only update allowed fields
    allowed_fields = ['first_name', 'last_name', 'phone']
    updated = False
    
    for field in allowed_fields:
        if field in data:
            setattr(user, field, data[field])
            updated = True
    
    if updated:
        user.updated_at = datetime.utcnow()
        db.session.commit()
    
    return jsonify({'message': 'Profile updated successfully'}), 200

@bp.route('/change-password', methods=['POST'])
@jwt_required()
def change_password():
    """Change user password"""
    current_user_id = get_jwt_identity()
    user = User.query.get(current_user_id)
    
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    data = request.get_json()
    
    if not user.check_password(data.get('current_password')):
        return jsonify({'error': 'Current password is incorrect'}), 400
    
    if data.get('new_password') != data.get('confirm_password'):
        return jsonify({'error': 'New passwords do not match'}), 400
    
    user.set_password(data['new_password'])
    user.updated_at = datetime.utcnow()
    db.session.commit()
    
    return jsonify({'message': 'Password changed successfully'}), 200

@bp.route('/forgot-password', methods=['POST'])
@csrf.exempt
def forgot_password():
    """Send password reset email"""
    data = request.get_json()
    form = ForgotPasswordForm(data=data)
    
    if form.validate():
        user = User.query.filter_by(email=form.email.data).first()
        if user and user.is_active:
            # Generate reset token
            reset_token = secrets.token_urlsafe(32)
            
            # Store in database (better than session for distributed systems)
            user.reset_token = reset_token
            user.reset_token_expiry = datetime.utcnow() + timedelta(hours=1)
            db.session.commit()
            
            # Send password reset email
            try:
                send_password_reset_email(user.email, reset_token)
            except Exception as e:
                print(f"Failed to send reset email: {e}")
                # Continue anyway
        
        # Always return success to prevent email enumeration
        return jsonify({
            'message': 'If an account exists with this email, you will receive reset instructions'
        }), 200
    
    return jsonify({'errors': form.errors}), 400

@bp.route('/reset-password', methods=['POST'])
@csrf.exempt
def reset_password():
    """Reset password with token"""
    data = request.get_json()
    form = ResetPasswordForm(data=data)
    
    if form.validate():
        token = data.get('token')
        
        if not token:
            return jsonify({'error': 'Reset token is required'}), 400
        
        # Find user with valid reset token
        user = User.query.filter_by(reset_token=token).first()
        
        if not user:
            return jsonify({'error': 'Invalid or expired reset token'}), 400
        
        # Check token expiry
        if user.reset_token_expiry and datetime.utcnow() > user.reset_token_expiry:
            user.reset_token = None
            user.reset_token_expiry = None
            db.session.commit()
            return jsonify({'error': 'Reset token has expired'}), 400
        
        # Update password
        user.set_password(form.password.data)
        user.reset_token = None
        user.reset_token_expiry = None
        user.updated_at = datetime.utcnow()
        db.session.commit()
        
        return jsonify({'message': 'Password reset successful'}), 200
    
    return jsonify({'errors': form.errors}), 400

@bp.route('/validate-token', methods=['GET'])
@jwt_required()
def validate_token():
    """Validate JWT token and return user info"""
    current_user_id = get_jwt_identity()
    user = User.query.get(current_user_id)
    
    if not user:
        return jsonify({'valid': False, 'error': 'User not found'}), 401
    
    # Get additional claims from token
    current_token = get_jwt()
    
    return jsonify({
        'valid': True,
        'user': {
            'id': user.id,
            'email': user.email,
            'username': user.username,
            'first_name': user.first_name,
            'last_name': user.last_name,
            'is_admin': user.is_admin,
            'is_active': user.is_active
        },
        'token_info': {
            'issued_at': current_token['iat'],
            'expires_at': current_token['exp'],
            'is_admin': current_token.get('is_admin', False)
        }
    }), 200

@bp.route('/me', methods=['GET'])
@jwt_required()
def get_current_user():
    """Get current user info (shorter version for frequent use)"""
    current_user_id = get_jwt_identity()
    user = User.query.get(current_user_id)
    
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    return jsonify({
        'id': user.id,
        'email': user.email,
        'username': user.username,
        'first_name': user.first_name,
        'last_name': user.last_name,
        'is_admin': user.is_admin
    }), 200