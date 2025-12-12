from flask_mail import Message
from app import mail
from flask import render_template, url_for

def send_welcome_email(to_email, name):
    """Send welcome email to new user"""
    subject = "Welcome to OneTime !"
    html = render_template('email/welcome.html', name=name)
    send_email(to_email, subject, html)

def send_order_confirmation(to_email, order, name):
    """Send order confirmation email"""
    subject = f"Order Confirmation - #{order.order_number}"
    html = render_template('email/order_confirmation.html', 
                         order=order, name=name)
    send_email(to_email, subject, html)

def send_order_status_update(to_email, order, new_status):
    """Send order status update email"""
    subject = f"Order #{order.order_number} Status Update"
    html = render_template('email/order_status_update.html',
                         order=order, new_status=new_status)
    send_email(to_email, subject, html)

def send_password_reset_email(to_email, reset_token):
    """Send password reset email"""
    reset_url = url_for('auth.reset_password', token=reset_token, _external=True)
    subject = "Password Reset Request - OneTime"
    html = render_template('email/password_reset.html', reset_url=reset_url)
    send_email(to_email, subject, html)

def send_email(to_email, subject, html):
    """Send email helper function"""
    msg = Message(
        subject=subject,
        recipients=[to_email],
        html=html,
        sender=current_app.config['MAIL_DEFAULT_SENDER']
    )
    mail.send(msg)