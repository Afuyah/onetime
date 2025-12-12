from flask_wtf import FlaskForm
from wtforms import StringField, TextAreaField, EmailField, BooleanField, IntegerField, FloatField
from wtforms.validators import DataRequired, Email, Length, Optional, NumberRange
from email_validator import validate_email, EmailNotValidError

class ContactForm(FlaskForm):
    """Contact form validation"""
    name = StringField('Name', validators=[
        DataRequired(),
        Length(min=2, max=100)
    ])
    
    email = EmailField('Email', validators=[
        DataRequired(),
        Email(),
        Length(max=120)
    ])
    
    subject = StringField('Subject', validators=[
        DataRequired(),
        Length(min=5, max=200)
    ])
    
    message = TextAreaField('Message', validators=[
        DataRequired(),
        Length(min=10, max=2000)
    ])
    
    subscribe = BooleanField('Subscribe to newsletter', default=False)

class NewsletterForm(FlaskForm):
    """Newsletter subscription form"""
    email = EmailField('Email', validators=[
        DataRequired(),
        Email(),
        Length(max=120)
    ])
    
    name = StringField('Name', validators=[
        Optional(),
        Length(max=100)
    ])

class AddressForm(FlaskForm):
    """Address validation form"""
    full_name = StringField('Full Name', validators=[
        DataRequired(),
        Length(min=2, max=160)
    ])
    
    street_address = StringField('Street Address', validators=[
        DataRequired(),
        Length(min=5, max=200)
    ])
    
    apartment = StringField('Apartment/Suite', validators=[
        Optional(),
        Length(max=50)
    ])
    
    city = StringField('City', validators=[
        DataRequired(),
        Length(min=2, max=100)
    ])
    
    state = StringField('State/Province', validators=[
        DataRequired(),
        Length(min=2, max=100)
    ])
    
    postal_code = StringField('Postal Code', validators=[
        DataRequired(),
        Length(min=3, max=20)
    ])
    
    country = StringField('Country', validators=[
        DataRequired(),
        Length(min=2, max=100)
    ])
    
    phone = StringField('Phone', validators=[
        DataRequired(),
        Length(min=10, max=20)
    ])

class ShippingCalculatorForm(FlaskForm):
    """Shipping calculator form"""
    zip_code = StringField('Zip Code', validators=[
        DataRequired(),
        Length(min=5, max=10)
    ])
    
    country = StringField('Country', validators=[
        DataRequired(),
        Length(min=2, max=100)
    ])
    
    weight = FloatField('Weight (kg)', validators=[
        DataRequired(),
        NumberRange(min=0.1, max=100)
    ])
    
    length = FloatField('Length (cm)', validators=[
        Optional(),
        NumberRange(min=1, max=200)
    ])
    
    width = FloatField('Width (cm)', validators=[
        Optional(),
        NumberRange(min=1, max=200)
    ])
    
    height = FloatField('Height (cm)', validators=[
        Optional(),
        NumberRange(min=1, max=200)
    ])

class CurrencyConverterForm(FlaskForm):
    """Currency converter form"""
    amount = FloatField('Amount', validators=[
        DataRequired(),
        NumberRange(min=0.01, max=1000000)
    ])
    
    from_currency = StringField('From Currency', validators=[
        DataRequired(),
        Length(min=3, max=3)
    ])
    
    to_currency = StringField('To Currency', validators=[
        DataRequired(),
        Length(min=3, max=3)
    ])

class FeedbackForm(FlaskForm):
    """User feedback form"""
    name = StringField('Name', validators=[
        DataRequired(),
        Length(min=2, max=100)
    ])
    
    email = EmailField('Email', validators=[
        DataRequired(),
        Email(),
        Length(max=120)
    ])
    
    rating = IntegerField('Rating', validators=[
        DataRequired(),
        NumberRange(min=1, max=5)
    ])
    
    feedback = TextAreaField('Feedback', validators=[
        DataRequired(),
        Length(min=10, max=1000)
    ])
    
    allow_contact = BooleanField('Allow us to contact you', default=True)

class SearchForm(FlaskForm):
    """Search form"""
    query = StringField('Search', validators=[
        DataRequired(),
        Length(min=2, max=100)
    ])
    
    category = IntegerField('Category', validators=[
        Optional()
    ])
    
    min_price = FloatField('Min Price', validators=[
        Optional(),
        NumberRange(min=0)
    ])
    
    max_price = FloatField('Max Price', validators=[
        Optional(),
        NumberRange(min=0)
    ])
    
    sort_by = StringField('Sort By', validators=[
        Optional()
    ])
    
    sort_order = StringField('Sort Order', validators=[
        Optional()
    ])

class BulkOrderForm(FlaskForm):
    """Bulk order inquiry form"""
    company_name = StringField('Company Name', validators=[
        DataRequired(),
        Length(min=2, max=200)
    ])
    
    contact_person = StringField('Contact Person', validators=[
        DataRequired(),
        Length(min=2, max=100)
    ])
    
    email = EmailField('Email', validators=[
        DataRequired(),
        Email(),
        Length(max=120)
    ])
    
    phone = StringField('Phone', validators=[
        DataRequired(),
        Length(min=10, max=20)
    ])
    
    quantity = IntegerField('Estimated Quantity', validators=[
        DataRequired(),
        NumberRange(min=10, max=10000)
    ])
    
    products = TextAreaField('Products of Interest', validators=[
        DataRequired(),
        Length(min=10, max=2000)
    ])
    
    timeline = StringField('Purchase Timeline', validators=[
        DataRequired(),
        Length(max=100)
    ])
    
    message = TextAreaField('Additional Message', validators=[
        Optional(),
        Length(max=2000)
    ])