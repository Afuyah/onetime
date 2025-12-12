from flask import jsonify, request, session
from flask_login import login_user, logout_user, login_required, current_user
from . import bp
from ..models import User
from app import db
from ..email.templates import send_welcome_email, send_password_reset_email
from app import csrf,db
import json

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
            last_name=form.last_name.data
        )
        user.set_password(form.password.data)
        
        db.session.add(user)
        db.session.commit()
        
        # Send welcome email
        send_welcome_email(user.email, user.first_name)
        
        # Log user in
        login_user(user, remember=True)
        
        return jsonify({
            'message': 'Registration successful',
            'user': {
                'id': user.id,
                'email': user.email,
                'username': user.username,
                'first_name': user.first_name,
                'last_name': user.last_name,
                'is_admin': user.is_admin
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
            
            login_user(user, remember=form.remember.data)
            
            return jsonify({
                'message': 'Login successful',
                'user': {
                    'id': user.id,
                    'email': user.email,
                    'username': user.username,
                    'first_name': user.first_name,
                    'last_name': user.last_name,
                    'is_admin': user.is_admin
                }
            }), 200
        
        return jsonify({'error': 'Invalid email or password'}), 401
    
    return jsonify({'errors': form.errors}), 400

@bp.route('/logout', methods=['POST'])
@login_required
def logout():
    """Log out the current user"""
    logout_user()
    return jsonify({'message': 'Logged out successfully'}), 200

@bp.route('/profile', methods=['GET'])
@login_required
def get_profile():
    """Get current user profile"""
    user = current_user
    return jsonify({
        'user': {
            'id': user.id,
            'email': user.email,
            'username': user.username,
            'first_name': user.first_name,
            'last_name': user.last_name,
            'phone': user.phone,
            'is_admin': user.is_admin,
            'created_at': user.created_at.isoformat()
        }
    }), 200

@bp.route('/profile', methods=['PUT'])
@login_required
def update_profile():
    """Update user profile"""
    data = request.get_json()
    user = current_user
    
    if 'first_name' in data:
        user.first_name = data['first_name']
    if 'last_name' in data:
        user.last_name = data['last_name']
    if 'phone' in data:
        user.phone = data['phone']
    
    db.session.commit()
    
    return jsonify({'message': 'Profile updated successfully'}), 200

@bp.route('/change-password', methods=['POST'])
@login_required
def change_password():
    """Change user password"""
    data = request.get_json()
    user = current_user
    
    if not user.check_password(data.get('current_password')):
        return jsonify({'error': 'Current password is incorrect'}), 400
    
    if data.get('new_password') != data.get('confirm_password'):
        return jsonify({'error': 'New passwords do not match'}), 400
    
    user.set_password(data['new_password'])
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
        if user:
            # Generate reset token (simplified - in production, use proper token generation)
            import secrets
            reset_token = secrets.token_urlsafe(32)
            session['reset_token'] = reset_token
            session['reset_email'] = user.email
            
            send_password_reset_email(user.email, reset_token)
        
        # Return success to prevent email enumeration
        return jsonify({'message': 'If an account exists with this email, you will receive reset instructions'}), 200
    
    return jsonify({'errors': form.errors}), 400

@bp.route('/reset-password', methods=['POST'])
@csrf.exempt
def reset_password():
    """Reset password with token"""
    data = request.get_json()
    form = ResetPasswordForm(data=data)
    
    if form.validate():
        email = session.get('reset_email')
        token = session.get('reset_token')
        
        if not email or not token or token != data.get('token'):
            return jsonify({'error': 'Invalid or expired reset token'}), 400
        
        user = User.query.filter_by(email=email).first()
        if user:
            user.set_password(form.password.data)
            db.session.commit()
            
            # Clear session
            session.pop('reset_token', None)
            session.pop('reset_email', None)
            
            return jsonify({'message': 'Password reset successful'}), 200
    
    return jsonify({'errors': form.errors}), 400