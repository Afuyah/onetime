from flask_mail import Message
from flask import render_template, url_for, current_app
from app import mail
from datetime import datetime

def send_welcome_email(to_email, name):
    """Send welcome email to new user"""
    subject = "Welcome to OneTime Scalable!"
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
    subject = "Password Reset Request - OneTime Scalable"
    html = render_template('email/password_reset.html', reset_url=reset_url)
    send_email(to_email, subject, html)

def send_contact_email(to_email, subject, body, from_email, from_name):
    """Send contact form email to admin"""
    html = render_template('email/contact.html', 
                         subject=subject,
                         body=body,
                         from_email=from_email,
                         from_name=from_name,
                         timestamp=datetime.utcnow())
    send_email(to_email, subject, html)

def send_contact_confirmation(to_email, name):
    """Send confirmation to user that their contact message was received"""
    subject = "We've Received Your Message - OneTime Scalable"
    html = render_template('email/contact_confirmation.html', name=name)
    send_email(to_email, subject, html)

def send_newsletter_welcome(to_email, name=None):
    """Send welcome email to newsletter subscribers"""
    subject = "Welcome to Our Newsletter - OneTime Scalable"
    html = render_template('email/newsletter_welcome.html', name=name, email=to_email)
    send_email(to_email, subject, html)

def send_product_restock_notification(to_email, product, users):
    """Send notification when a product is back in stock"""
    subject = f"Back in Stock: {product.name}"
    html = render_template('email/product_restock.html', 
                         product=product,
                         users_count=len(users))
    send_email(to_email, subject, html)

def send_price_drop_notification(to_email, product, old_price, new_price):
    """Send notification when a product price drops"""
    discount = ((old_price - new_price) / old_price) * 100
    subject = f"Price Drop Alert: {product.name}"
    html = render_template('email/price_drop.html',
                         product=product,
                         old_price=old_price,
                         new_price=new_price,
                         discount=discount)
    send_email(to_email, subject, html)

def send_abandoned_cart_reminder(to_email, cart_items, name):
    """Send reminder for abandoned cart"""
    subject = "Complete Your Purchase - Items Waiting in Your Cart"
    html = render_template('email/abandoned_cart.html',
                         cart_items=cart_items,
                         name=name)
    send_email(to_email, subject, html)

def send_shipping_notification(to_email, order, tracking_number, carrier):
    """Send shipping notification with tracking information"""
    subject = f"Your Order #{order.order_number} Has Shipped!"
    html = render_template('email/shipping_notification.html',
                         order=order,
                         tracking_number=tracking_number,
                         carrier=carrier)
    send_email(to_email, subject, html)

def send_delivery_confirmation(to_email, order):
    """Send delivery confirmation email"""
    subject = f"Your Order #{order.order_number} Has Been Delivered"
    html = render_template('email/delivery_confirmation.html',
                         order=order)
    send_email(to_email, subject, html)

def send_feedback_request(to_email, order, name):
    """Send feedback request after delivery"""
    subject = f"How Was Your Experience with Order #{order.order_number}?"
    html = render_template('email/feedback_request.html',
                         order=order,
                         name=name)
    send_email(to_email, subject, html)

def send_bulk_order_inquiry(to_email, inquiry_data):
    """Send bulk order inquiry to sales team"""
    subject = f"New Bulk Order Inquiry from {inquiry_data['company_name']}"
    html = render_template('email/bulk_order_inquiry.html',
                         inquiry=inquiry_data)
    send_email(to_email, subject, html)

def send_admin_notification(notification_type, data):
    """Send notification to admin"""
    if notification_type == 'new_order':
        subject = f"New Order Received: #{data['order_number']}"
        html = render_template('email/admin_new_order.html', data=data)
    elif notification_type == 'high_value_order':
        subject = f"High Value Order Alert: #{data['order_number']}"
        html = render_template('email/admin_high_value_order.html', data=data)
    elif notification_type == 'customer_support':
        subject = f"New Customer Support Request from {data['customer_name']}"
        html = render_template('email/admin_customer_support.html', data=data)
    else:
        return False
    
    # Get admin emails from config
    admin_emails = current_app.config.get('ADMIN_EMAILS', '').split(',')
    admin_emails = [email.strip() for email in admin_emails if email.strip()]
    
    if admin_emails:
        send_email(admin_emails, subject, html)
        return True
    
    return False

def send_coupon_code(to_email, coupon_code, discount_percent, name, expiry_date):
    """Send coupon code to customer"""
    subject = f"Special Offer: {discount_percent}% Off Your Next Purchase!"
    html = render_template('email/coupon.html',
                         coupon_code=coupon_code,
                         discount_percent=discount_percent,
                         name=name,
                         expiry_date=expiry_date)
    send_email(to_email, subject, html)

def send_referral_invitation(to_email, referrer_name, referral_link):
    """Send referral invitation email"""
    subject = f"{referrer_name} Invites You to Shop at OneTime Scalable"
    html = render_template('email/referral_invitation.html',
                         referrer_name=referrer_name,
                         referral_link=referral_link)
    send_email(to_email, subject, html)

def send_account_deactivation_warning(to_email, name, days_left):
    """Send warning before account deactivation due to inactivity"""
    subject = f"Account Deactivation Warning - {days_left} Days Left"
    html = render_template('email/account_deactivation_warning.html',
                         name=name,
                         days_left=days_left)
    send_email(to_email, subject, html)

def send_monthly_newsletter(to_email, name, featured_products, news, exclusive_offers):
    """Send monthly newsletter"""
    subject = f"OneTime Scalable Monthly Newsletter - {datetime.now().strftime('%B %Y')}"
    html = render_template('email/monthly_newsletter.html',
                         name=name,
                         featured_products=featured_products,
                         news=news,
                         exclusive_offers=exclusive_offers,
                         month=datetime.now().strftime('%B %Y'))
    send_email(to_email, subject, html)

def send_email(to_email, subject, html):
    """Send email helper function"""
    if not to_email:
        return False
    
    # Handle single email or list of emails
    if isinstance(to_email, str):
        recipients = [to_email]
    else:
        recipients = to_email
    
    try:
        msg = Message(
            subject=subject,
            recipients=recipients,
            html=html,
            sender=current_app.config['MAIL_DEFAULT_SENDER']
        )
        mail.send(msg)
        print(f"Email sent successfully to {recipients}")
        return True
    except Exception as e:
        print(f"Failed to send email: {str(e)}")
        return False