from datetime import datetime
from enum import Enum
import uuid
import json
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import CheckConstraint, Index, func, event, text
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.ext.declarative import declared_attr
from sqlalchemy.orm import validates, backref
from sqlalchemy.ext.mutable import MutableDict, MutableList
from app import db
import decimal


# ==================== MUTABLE TYPES FOR JSON ====================
class JSONEncodedDict(db.TypeDecorator):
    """Enables JSON storage by encoding and decoding on the fly."""
    impl = db.Text

    def process_bind_param(self, value, dialect):
        if value is None:
            return '{}'
        return json.dumps(value)

    def process_result_value(self, value, dialect):
        if value is None:
            return {}
        return json.loads(value)


# ==================== MIXINS ====================
class TimestampMixin:
    """Mixin for created_at and updated_at timestamps"""
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, 
                          onupdate=datetime.utcnow, nullable=False)


class SoftDeleteMixin:
    """Mixin for soft delete functionality"""

    is_active = db.Column(db.Boolean, nullable=False, default=True)
    deleted_at = db.Column(db.DateTime, nullable=True)

    def soft_delete(self):
        self.is_active = False
        self.deleted_at = datetime.utcnow()

    def restore(self):
        self.is_active = True
        self.deleted_at = None

    @classmethod
    def active(cls):
        return cls.query.filter(cls.is_active.is_(True))



class UserTrackMixin:
    """Mixin for tracking user who created/updated records"""
    created_by_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    updated_by_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    
    @declared_attr
    def created_by(cls):
        return db.relationship(
            'User',
            foreign_keys=[cls.created_by_id],
            backref=db.backref(f'created_{cls.__name__.lower()}s', lazy='dynamic')
        )
    
    @declared_attr
    def updated_by(cls):
        return db.relationship(
            'User',
            foreign_keys=[cls.updated_by_id],
            backref=db.backref(f'updated_{cls.__name__.lower()}s', lazy='dynamic')
        )


class SearchableMixin:
    """Mixin for search functionality"""
    
    @classmethod
    def search(cls, query, fields=None):
        """
        Basic search across text fields
        """
        if not query:
            return cls.query
        
        if not fields:
            # Get all string columns
            fields = [col.name for col in cls.__table__.columns 
                     if isinstance(col.type, (db.String, db.Text))]
        
        search_terms = query.split()
        conditions = []
        
        for field in fields:
            for term in search_terms:
                column = getattr(cls, field)
                conditions.append(column.ilike(f'%{term}%'))
        
        return cls.query.filter(db.or_(*conditions))


# ==================== ENUMS ====================
class OrderStatus(Enum):
    PENDING = 'pending'
    CONFIRMED = 'confirmed'
    PROCESSING = 'processing'
    SHIPPED = 'shipped'
    DELIVERED = 'delivered'
    CANCELLED = 'cancelled'
    REFUNDED = 'refunded'
    PARTIALLY_REFUNDED = 'partially_refunded'


class PaymentStatus(Enum):
    PENDING = 'pending'
    AUTHORIZED = 'authorized'
    PAID = 'paid'
    FAILED = 'failed'
    REFUNDED = 'refunded'
    PARTIALLY_REFUNDED = 'partially_refunded'
    CANCELLED = 'cancelled'


class AddressType(Enum):
    BILLING = 'billing'
    SHIPPING = 'shipping'


class PaymentMethod(Enum):
    CREDIT_CARD = 'credit_card'
    DEBIT_CARD = 'debit_card'
    PAYPAL = 'paypal'
    STRIPE = 'stripe'
    BANK_TRANSFER = 'bank_transfer'
    COD = 'cod'
    WALLET = 'wallet'


class StockChangeReason(Enum):
    PURCHASE = 'purchase'
    RESTOCK = 'restock'
    ADJUSTMENT = 'adjustment'
    RETURN = 'return'
    DAMAGE = 'damage'
    EXPIRED = 'expired'
    TRANSFER = 'transfer'


class NotificationType(Enum):
    ORDER = 'order'
    PAYMENT = 'payment'
    SHIPPING = 'shipping'
    PRODUCT = 'product'
    SYSTEM = 'system'
    PROMOTION = 'promotion'


# ==================== MODELS ====================
class User(UserMixin, SoftDeleteMixin, TimestampMixin,  db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    first_name = db.Column(db.String(80))
    last_name = db.Column(db.String(80))
    phone = db.Column(db.String(20))
    avatar_url = db.Column(db.String(500))
    is_admin = db.Column(db.Boolean, default=False)
    is_staff = db.Column(db.Boolean, default=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    last_login = db.Column(db.DateTime)
    email_verified = db.Column(db.Boolean, default=False)
    email_verified_at = db.Column(db.DateTime)
    phone_verified = db.Column(db.Boolean, default=False)
    two_factor_enabled = db.Column(db.Boolean, default=False)
    
    # JWT & Security fields
    reset_token = db.Column(db.String(256), index=True)
    reset_token_expiry = db.Column(db.DateTime)
    refresh_token = db.Column(db.String(512), index=True)
    refresh_token_expiry = db.Column(db.DateTime)
    jwt_token_version = db.Column(db.Integer, default=1)  # For token invalidation
    
    # Preferences
    newsletter_subscribed = db.Column(db.Boolean, default=True)
    language = db.Column(db.String(10), default='en')
    currency = db.Column(db.String(3), default='USD')
    timezone = db.Column(db.String(50), default='UTC')
    
    # Security
    failed_login_attempts = db.Column(db.Integer, default=0)
    locked_until = db.Column(db.DateTime)
    security_key = db.Column(db.String(100))  # For additional security
    
    # Wallet/Account balance
    account_balance = db.Column(db.Numeric(12, 2), default=0.00)
    loyalty_points = db.Column(db.Integer, default=0)
    
    # Indexes
    __table_args__ = (
        Index('idx_user_created', 'created_at'),
        Index('idx_user_status', 'email_verified'),
        Index('idx_user_active', 'is_active'),
        Index('idx_user_reset_token', 'reset_token'),
        Index('idx_user_refresh_token', 'refresh_token'),
        CheckConstraint('account_balance >= 0', name='check_account_balance_positive'),
    )
    
    # Relationships (lazy='dynamic' for better control)
    addresses = db.relationship('Address', backref='user', lazy='dynamic',
                              cascade='all, delete-orphan', passive_deletes=True)
    orders = db.relationship('Order', backref='user', lazy='dynamic',
                           cascade='all, delete-orphan', passive_deletes=True)
    cart_items = db.relationship('CartItem', backref='user', lazy='dynamic',
                               cascade='all, delete-orphan', passive_deletes=True)
    wishlist_items = db.relationship('Wishlist', backref='user', lazy='dynamic',
                                   cascade='all, delete-orphan', passive_deletes=True)
    reviews = db.relationship('Review', backref='user', lazy='dynamic',
                            cascade='all, delete-orphan', passive_deletes=True)
    notifications = db.relationship('Notification', backref='user', lazy='dynamic',
                                  cascade='all, delete-orphan', passive_deletes=True)
    payment_methods = db.relationship('UserPaymentMethod', backref='user', lazy='dynamic',
                                    cascade='all, delete-orphan', passive_deletes=True)
    wallet_transactions = db.relationship('WalletTransaction', backref='user', lazy='dynamic',
                                        cascade='all, delete-orphan', passive_deletes=True)
    
    # Validations
    @validates('email')
    def validate_email(self, key, email):
        if not email or '@' not in email:
            raise ValueError('Invalid email address')
        return email.lower().strip()
    
    @validates('phone')
    def validate_phone(self, key, phone):
        if phone and not phone.replace('+', '').replace(' ', '').replace('-', '').isdigit():
            raise ValueError('Invalid phone number')
        return phone
    
    @validates('currency')
    def validate_currency(self, key, currency):
        valid_currencies = ['USD', 'EUR', 'GBP', 'CAD', 'AUD', 'JPY']
        if currency and currency.upper() not in valid_currencies:
            raise ValueError(f'Currency must be one of: {", ".join(valid_currencies)}')
        return currency.upper() if currency else 'USD'
    
    def set_password(self, password):
        """Set password with validation"""
        if len(password) < 8:
            raise ValueError('Password must be at least 8 characters')
        if len(password) > 128:
            raise ValueError('Password must be less than 128 characters')
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        """Check if password matches hash"""
        return check_password_hash(self.password_hash, password)
    
    def increment_failed_login(self):
        """Increment failed login attempts and lock if too many"""
        self.failed_login_attempts += 1
        if self.failed_login_attempts >= 5:
            self.locked_until = datetime.utcnow() + timedelta(minutes=30)
        return self.failed_login_attempts
    
    def reset_failed_logins(self):
        """Reset failed login attempts"""
        self.failed_login_attempts = 0
        self.locked_until = None
    
    def is_locked(self):
        """Check if account is locked"""
        if self.locked_until and self.locked_until > datetime.utcnow():
            return True
        return False
    
    def get_full_name(self):
        """Get user's full name"""
        name = f"{self.first_name or ''} {self.last_name or ''}".strip()
        return name or self.username
    
    def set_reset_token(self, token, expiry_hours=1):
        """Set password reset token"""
        self.reset_token = token
        self.reset_token_expiry = datetime.utcnow() + timedelta(hours=expiry_hours)
    
    def clear_reset_token(self):
        """Clear password reset token"""
        self.reset_token = None
        self.reset_token_expiry = None
    
    def set_refresh_token(self, token, expiry_days=30):
        """Set refresh token for JWT"""
        self.refresh_token = token
        self.refresh_token_expiry = datetime.utcnow() + timedelta(days=expiry_days)
    
    def clear_refresh_token(self):
        """Clear refresh token"""
        self.refresh_token = None
        self.refresh_token_expiry = None
    
    def increment_token_version(self):
        """Increment token version to invalidate all tokens"""
        self.jwt_token_version += 1
    
    def verify_email(self):
        """Mark email as verified"""
        self.email_verified = True
        self.email_verified_at = datetime.utcnow()
    
    def verify_phone(self):
        """Mark phone as verified"""
        self.phone_verified = True
    
    @property
    def default_shipping_address(self):
        return self.addresses.filter_by(
            address_type=AddressType.SHIPPING,
            is_default=True,
            is_active=True
        ).first()
    
    @property
    def default_billing_address(self):
        return self.addresses.filter_by(
            address_type=AddressType.BILLING,
            is_default=True,
            is_active=True
        ).first()
    
    def get_cart_summary(self):
        """Get user's cart summary"""
        result = db.session.query(
            func.sum(CartItem.quantity).label('total_items'),
            func.sum(CartItem.quantity * Product.price).label('total_price')
        ).join(Product).filter(
            CartItem.user_id == self.id,
            Product.is_active == True,
            Product.in_stock == True
        ).first()
        
        return {
            'total_items': result.total_items or 0,
            'total_price': float(result.total_price or 0.0)
        }
    
    def has_purchased_product(self, product_id):
        """Check if user has purchased a product"""
        return self.orders.filter(
            Order.payment_status == PaymentStatus.PAID,
            Order.items.any(OrderItem.product_id == product_id)
        ).first() is not None
    
    def add_to_wallet(self, amount, reason, reference_id=None):
        """Add funds to user's wallet"""
        if amount <= 0:
            raise ValueError('Amount must be positive')
        
        self.account_balance += amount
        
        # Create transaction record
        transaction = WalletTransaction(
            user_id=self.id,
            amount=amount,
            transaction_type='credit',
            balance_after=self.account_balance,
            reason=reason,
            reference_id=reference_id
        )
        db.session.add(transaction)
        return transaction
    
    def deduct_from_wallet(self, amount, reason, reference_id=None):
        """Deduct funds from user's wallet"""
        if amount <= 0:
            raise ValueError('Amount must be positive')
        
        if self.account_balance < amount:
            raise ValueError('Insufficient funds')
        
        self.account_balance -= amount
        
        # Create transaction record
        transaction = WalletTransaction(
            user_id=self.id,
            amount=amount,
            transaction_type='debit',
            balance_after=self.account_balance,
            reason=reason,
            reference_id=reference_id
        )
        db.session.add(transaction)
        return transaction
    
    def to_dict(self, include_sensitive=False):
        """Convert user to dictionary for API responses"""
        data = {
            'id': self.id,
            'email': self.email,
            'username': self.username,
            'first_name': self.first_name,
            'last_name': self.last_name,
            'full_name': self.get_full_name(),
            'avatar_url': self.avatar_url,
            'is_admin': self.is_admin,
            'is_staff': self.is_staff,
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'last_login': self.last_login.isoformat() if self.last_login else None,
            'account_balance': float(self.account_balance),
            'loyalty_points': self.loyalty_points,
            'language': self.language,
            'currency': self.currency,
            'timezone': self.timezone
        }
        
        if include_sensitive:
            data.update({
                'phone': self.phone,
                'email_verified': self.email_verified,
                'email_verified_at': self.email_verified_at.isoformat() if self.email_verified_at else None,
                'phone_verified': self.phone_verified,
                'two_factor_enabled': self.two_factor_enabled,
                'newsletter_subscribed': self.newsletter_subscribed,
            })
        
        return data
    
    def get_jwt_claims(self):
        """Get claims to include in JWT token"""
        return {
            'email': self.email,
            'username': self.username,
            'is_admin': self.is_admin,
            'is_staff': self.is_staff,
            'email_verified': self.email_verified,
            'token_version': self.jwt_token_version,
            'currency': self.currency,
            'language': self.language
        }
    
    def __repr__(self):
        return f'<User {self.username} ({self.email})>'


class Address(TimestampMixin, SoftDeleteMixin, db.Model):
    __tablename__ = 'addresses'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), 
                       nullable=False, index=True)
    address_type = db.Column(SQLEnum(AddressType), nullable=False, index=True)
    label = db.Column(db.String(50))
    full_name = db.Column(db.String(160), nullable=False)
    company = db.Column(db.String(100))
    street_address = db.Column(db.String(200), nullable=False)
    apartment_suite = db.Column(db.String(100))
    city = db.Column(db.String(100), nullable=False)
    state = db.Column(db.String(100))
    postal_code = db.Column(db.String(20), nullable=False)
    country = db.Column(db.String(100), nullable=False)
    country_code = db.Column(db.String(2))
    phone = db.Column(db.String(20))
    is_default = db.Column(db.Boolean, default=False, index=True)
    
    # Indexes
    __table_args__ = (
        Index('idx_address_user_type_default', 'user_id', 'address_type', 'is_default'),
        Index('idx_address_user_active', 'user_id', 'is_active'),
        Index('idx_address_country', 'country', 'is_active'),
        db.UniqueConstraint('user_id', 'label', 'address_type', 
                          name='uq_address_user_label_type'),
    )
    
    def get_formatted(self, html=False):
        lines = [
            self.full_name,
            self.company,
            self.street_address,
            self.apartment_suite,
            f"{self.city}, {self.state} {self.postal_code}",
            self.country,
            f"Phone: {self.phone}" if self.phone else None
        ]
        
        lines = [line for line in lines if line]
        separator = '<br>' if html else '\n'
        return separator.join(lines)
    
    def to_dict(self):
        return {
            'id': self.id,
            'address_type': self.address_type.value,
            'label': self.label,
            'full_name': self.full_name,
            'company': self.company,
            'street_address': self.street_address,
            'apartment_suite': self.apartment_suite,
            'city': self.city,
            'state': self.state,
            'postal_code': self.postal_code,
            'country': self.country,
            'country_code': self.country_code,
            'phone': self.phone,
            'is_default': self.is_default,
            'is_active': self.is_active,
            'formatted': self.get_formatted()
        }
    
    def __repr__(self):
        return f'<Address {self.id} ({self.address_type.value})>'


class Category(TimestampMixin, SoftDeleteMixin, UserTrackMixin, SearchableMixin, db.Model):
    __tablename__ = 'categories'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    slug = db.Column(db.String(100), unique=True, nullable=False, index=True)
    description = db.Column(db.Text)
    parent_id = db.Column(db.Integer, db.ForeignKey('categories.id', ondelete='SET NULL'), 
                         index=True)
    image_url = db.Column(db.String(300))
    banner_url = db.Column(db.String(300))
    display_order = db.Column(db.Integer, default=0)
    meta_title = db.Column(db.String(200))
    meta_description = db.Column(db.String(500))
    meta_keywords = db.Column(db.String(300))
    
    # Self-referential relationship
    parent = db.relationship('Category', remote_side=[id], backref='subcategories')
    
    # Indexes
    __table_args__ = (
        Index('idx_category_parent_active', 'parent_id', 'is_active'),
        Index('idx_category_order', 'display_order', 'is_active'),
        Index('idx_category_slug_active', 'slug', 'is_active'),
    )
    
    @property
    def product_count(self):
        return self.products.filter_by(is_active=True).count()
    
    @property
    def breadcrumbs(self):
        breadcrumbs = []
        current = self
        while current:
            breadcrumbs.insert(0, {'id': current.id, 'name': current.name, 'slug': current.slug})
            current = current.parent
        return breadcrumbs
    
    def get_active_subcategories(self, recursive=False):
        """Get active subcategories, optionally recursively"""
        subcategories = self.subcategories.filter_by(is_active=True).all()
        
        if recursive:
            for subcat in subcategories[:]:
                subcategories.extend(subcat.get_active_subcategories(recursive=True))
        
        return subcategories
    
    def to_dict(self, include_children=False, include_counts=False):
        data = {
            'id': self.id,
            'name': self.name,
            'slug': self.slug,
            'description': self.description,
            'parent_id': self.parent_id,
            'image_url': self.image_url,
            'banner_url': self.banner_url,
            'display_order': self.display_order,
            'is_active': self.is_active,
            'breadcrumbs': self.breadcrumbs
        }
        
        if include_counts:
            data['product_count'] = self.product_count
            data['subcategory_count'] = self.subcategories.filter_by(is_active=True).count()
        
        if include_children:
            data['subcategories'] = [
                cat.to_dict(include_counts=include_counts) 
                for cat in self.subcategories.filter_by(is_active=True).all()
            ]
        
        return data
    
    def __repr__(self):
        return f'<Category {self.name}>'


class Product(TimestampMixin, SoftDeleteMixin, UserTrackMixin, SearchableMixin, db.Model):
    __tablename__ = 'products'
    
    id = db.Column(db.Integer, primary_key=True)
    sku = db.Column(db.String(50), unique=True, nullable=False, index=True)
    name = db.Column(db.String(200), nullable=False)
    slug = db.Column(db.String(200), unique=True, nullable=False, index=True)
    short_description = db.Column(db.String(500))
    description = db.Column(db.Text)
    price = db.Column(db.Numeric(10, 2), nullable=False)
    compare_at_price = db.Column(db.Numeric(10, 2))  # Original price before discount
    cost_price = db.Column(db.Numeric(10, 2))
    category_id = db.Column(db.Integer, db.ForeignKey('categories.id', ondelete='SET NULL'), 
                           nullable=False, index=True)
    brand_id = db.Column(db.Integer, db.ForeignKey('brands.id', ondelete='SET NULL'), 
                        index=True)
    model = db.Column(db.String(100))
    weight = db.Column(db.Numeric(8, 3))
    weight_unit = db.Column(db.String(10), default='kg')
    dimensions = db.Column(db.String(50))
    volume = db.Column(db.Numeric(10, 3))
    
    # Specifications - using mutable JSON with default
    specifications = db.Column(MutableDict.as_mutable(JSONEncodedDict), default=dict, nullable=False)
    
    # Images - using mutable list with default
    images = db.Column(MutableList.as_mutable(JSONEncodedDict), default=list, nullable=False)
    thumbnail = db.Column(db.String(500))
    
    # Stock and availability
    stock_quantity = db.Column(db.Integer, default=0)
    low_stock_threshold = db.Column(db.Integer, default=10)
    min_order_quantity = db.Column(db.Integer, default=1)
    max_order_quantity = db.Column(db.Integer)
    in_stock = db.Column(db.Boolean, default=True, index=True)
    is_featured = db.Column(db.Boolean, default=False, index=True)
    is_bestseller = db.Column(db.Boolean, default=False, index=True)
    is_new = db.Column(db.Boolean, default=True, index=True)
    is_digital = db.Column(db.Boolean, default=False)  # For downloadable products
    download_url = db.Column(db.String(500))
    
    # SEO fields
    meta_title = db.Column(db.String(200))
    meta_description = db.Column(db.String(500))
    meta_keywords = db.Column(db.String(300))
    canonical_url = db.Column(db.String(500))
    
    # Analytics
    view_count = db.Column(db.Integer, default=0)
    purchase_count = db.Column(db.Integer, default=0)
    
    # Relationships
    category = db.relationship('Category', backref=db.backref('products', lazy='dynamic',
                           cascade='all, delete-orphan', passive_deletes=True))
    brand = db.relationship('Brand', backref=db.backref('products', lazy='dynamic',
                       cascade='all, delete-orphan', passive_deletes=True))
    variants = db.relationship('ProductVariant', backref='product', lazy='dynamic',
                             cascade='all, delete-orphan', passive_deletes=True)
    
    # Indexes and constraints
    __table_args__ = (
        Index('idx_product_category_active', 'category_id', 'is_active'),
        Index('idx_product_price_range', 'price', 'is_active'),
        Index('idx_product_stock_status', 'in_stock', 'stock_quantity'),
        Index('idx_product_featured_active', 'is_featured', 'is_active'),
        Index('idx_product_bestseller_active', 'is_bestseller', 'is_active'),
        Index('idx_product_brand_active', 'brand_id', 'is_active'),
        Index('idx_product_views', 'view_count'),
        Index('idx_product_purchases', 'purchase_count'),
        CheckConstraint('price >= 0', name='check_price_positive'),
        CheckConstraint('stock_quantity >= 0', name='check_stock_positive'),
        CheckConstraint('cost_price >= 0 OR cost_price IS NULL', 
                       name='check_cost_price'),
        CheckConstraint('min_order_quantity > 0', name='check_min_order_positive'),
    )
    
    @property
    def final_price(self):
        """Get final price (with compare_at_price as reference for discounts)"""
        return float(self.compare_at_price) if self.compare_at_price else float(self.price)
    
    @property
    def discount_percentage(self):
        """Calculate discount percentage"""
        if self.compare_at_price and self.price < self.compare_at_price:
            discount = float(self.compare_at_price) - float(self.price)
            return round((discount / float(self.compare_at_price)) * 100, 1)
        return 0
    
    @property
    def has_variants(self):
        """Check if product has variants"""
        return self.variants.count() > 0
    
    @property
    def default_variant(self):
        """Get default variant (first variant or self if no variants)"""
        if self.has_variants:
            return self.variants.filter_by(is_default=True).first() or self.variants.first()
        return self
    
    def is_available(self, quantity=1):
        """Check if product is available in required quantity"""
        if self.has_variants:
            # For variant products, check individual variants
            return False  # This should be handled at variant level
        return (self.is_active and 
                self.in_stock and 
                self.stock_quantity >= quantity and
                quantity >= self.min_order_quantity and
                (self.max_order_quantity is None or quantity <= self.max_order_quantity))
    
    def update_stock(self, quantity_change, reason, reference_id=None, user_id=None):
        """Update stock quantity and log change"""
        if self.stock_quantity + quantity_change < 0:
            raise ValueError('Insufficient stock')
        
        self.stock_quantity += quantity_change
        self.in_stock = self.stock_quantity > 0
        
        # Log stock change
        StockHistory.create(
            product_id=self.id,
            quantity_change=quantity_change,
            new_quantity=self.stock_quantity,
            reason=reason,
            reference_id=reference_id,
            created_by_id=user_id
        )
    
    def increment_views(self):
        """Increment view count"""
        self.view_count += 1
    
    def increment_purchases(self, quantity=1):
        """Increment purchase count"""
        self.purchase_count += quantity
    
    def to_dict(self, include_details=False, include_variants=False):
        data = {
            'id': self.id,
            'sku': self.sku,
            'name': self.name,
            'slug': self.slug,
            'short_description': self.short_description,
            'price': float(self.price),
            'compare_at_price': float(self.compare_at_price) if self.compare_at_price else None,
            'final_price': self.final_price,
            'discount_percentage': self.discount_percentage,
            'category_id': self.category_id,
            'brand_id': self.brand_id,
            'thumbnail': self.thumbnail,
            'in_stock': self.in_stock,
            'stock_quantity': self.stock_quantity,
            'is_featured': self.is_featured,
            'is_bestseller': self.is_bestseller,
            'is_new': self.is_new,
            'is_digital': self.is_digital,
            'view_count': self.view_count,
            'purchase_count': self.purchase_count,
            'has_variants': self.has_variants
        }
        
        if include_details:
            data.update({
                'description': self.description,
                'specifications': self.specifications,
                'images': self.images,
                'weight': float(self.weight) if self.weight else None,
                'weight_unit': self.weight_unit,
                'dimensions': self.dimensions,
                'category': self.category.to_dict() if self.category else None,
                'brand': self.brand.to_dict() if self.brand else None
            })
        
        if include_variants and self.has_variants:
            data['variants'] = [variant.to_dict() for variant in self.variants.all()]
        
        return data
    
    def __repr__(self):
        return f'<Product {self.name} ({self.sku})>'


class ProductVariant(TimestampMixin, SoftDeleteMixin, db.Model):
    __tablename__ = 'product_variants'
    
    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id', ondelete='CASCADE'), 
                          nullable=False, index=True)
    sku = db.Column(db.String(50), unique=True, nullable=False, index=True)
    name = db.Column(db.String(200))
    
    # Variant options (e.g., {"color": "red", "size": "M"})
    options = db.Column(MutableDict.as_mutable(JSONEncodedDict), default=dict, nullable=False)
    
    # Pricing and stock
    price = db.Column(db.Numeric(10, 2))
    compare_at_price = db.Column(db.Numeric(10, 2))
    stock_quantity = db.Column(db.Integer, default=0)
    low_stock_threshold = db.Column(db.Integer, default=10)
    in_stock = db.Column(db.Boolean, default=True, index=True)
    is_default = db.Column(db.Boolean, default=False, index=True)
    
    # Additional fields
    weight = db.Column(db.Numeric(8, 3))
    image_url = db.Column(db.String(500))
    
    # Indexes
    __table_args__ = (
        Index('idx_variant_product', 'product_id', 'is_active'),
        Index('idx_variant_sku_active', 'sku', 'is_active'),
        db.UniqueConstraint('product_id', 'sku', name='uq_variant_product_sku'),
        CheckConstraint('price >= 0', name='check_variant_price_positive'),
        CheckConstraint('stock_quantity >= 0', name='check_variant_stock_positive'),
    )
    
    @property
    def final_price(self):
        return float(self.price) if self.price else float(self.product.price)
    
    def is_available(self, quantity=1):
        return (self.is_active and 
                self.in_stock and 
                self.stock_quantity >= quantity)
    
    def to_dict(self):
        return {
            'id': self.id,
            'product_id': self.product_id,
            'sku': self.sku,
            'name': self.name,
            'options': self.options,
            'price': float(self.price) if self.price else None,
            'final_price': self.final_price,
            'stock_quantity': self.stock_quantity,
            'in_stock': self.in_stock,
            'is_default': self.is_default,
            'image_url': self.image_url
        }
    
    def __repr__(self):
        return f'<ProductVariant {self.sku} of Product {self.product_id}>'


class Brand(TimestampMixin, SoftDeleteMixin, UserTrackMixin, db.Model):
    __tablename__ = 'brands'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    slug = db.Column(db.String(100), unique=True, nullable=False, index=True)
    description = db.Column(db.Text)
    logo_url = db.Column(db.String(500))
    website = db.Column(db.String(200))
    is_featured = db.Column(db.Boolean, default=False, index=True)
    
    # SEO fields
    meta_title = db.Column(db.String(200))
    meta_description = db.Column(db.String(500))
    
    # Indexes
    __table_args__ = (
        Index('idx_brand_featured_active', 'is_featured', 'is_active'),
        Index('idx_brand_slug_active', 'slug', 'is_active'),
    )
    
    @property
    def product_count(self):
        return self.products.filter_by(is_active=True).count()
    
    def to_dict(self, include_counts=False):
        data = {
            'id': self.id,
            'name': self.name,
            'slug': self.slug,
            'description': self.description,
            'logo_url': self.logo_url,
            'website': self.website,
            'is_featured': self.is_featured,
            'is_active': self.is_active
        }
        
        if include_counts:
            data['product_count'] = self.product_count
        
        return data
    
    def __repr__(self):
        return f'<Brand {self.name}>'


class CartItem(TimestampMixin, db.Model):
    __tablename__ = 'cart_items'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), 
                       nullable=False, index=True)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id', ondelete='CASCADE'), 
                          nullable=True, index=True)
    variant_id = db.Column(db.Integer, db.ForeignKey('product_variants.id', ondelete='CASCADE'), 
                          nullable=True, index=True)
    quantity = db.Column(db.Integer, default=1, nullable=False)
    
    # Customizations
    customizations = db.Column(MutableDict.as_mutable(JSONEncodedDict), default=dict, nullable=False)
    
    # Indexes
    __table_args__ = (
        db.UniqueConstraint('user_id', 'product_id', 'variant_id', 
                          name='uq_cart_user_product_variant'),
        Index('idx_cart_user_created', 'user_id', 'created_at'),
        CheckConstraint('quantity > 0', name='check_cart_quantity_positive'),
        CheckConstraint('product_id IS NOT NULL OR variant_id IS NOT NULL', 
                       name='check_cart_has_product_or_variant'),
    )
    
    @property
    def item(self):
        """Get the actual item (product or variant)"""
        if self.variant_id:
            return self.variant
        return self.product
    
    @property
    def price(self):
        """Get price of the item"""
        if self.variant_id:
            return self.variant.final_price
        return self.product.final_price
    
    @property
    def subtotal(self):
        """Calculate item subtotal"""
        return float(self.price) * self.quantity
    
    def is_available(self):
        """Check if item is still available"""
        if not self.item or not self.item.is_active:
            return False
        
        if self.variant_id:
            return self.variant.is_available(self.quantity)
        else:
            return self.product.is_available(self.quantity)
    
    def update_quantity(self, quantity):
        """Update quantity with validation"""
        if quantity <= 0:
            raise ValueError('Quantity must be positive')
        
        if not self.is_available():
            raise ValueError('Item is no longer available')
        
        self.quantity = quantity
        return True
    
    def to_dict(self):
        return {
            'id': self.id,
            'product_id': self.product_id,
            'variant_id': self.variant_id,
            'quantity': self.quantity,
            'price': float(self.price),
            'subtotal': self.subtotal,
            'customizations': self.customizations,
            'item': self.item.to_dict() if self.item else None,
            'is_available': self.is_available()
        }
    
    def __repr__(self):
        return f'<CartItem User:{self.user_id} Item:{self.product_id or self.variant_id}>'


class Order(TimestampMixin, SoftDeleteMixin, db.Model):
    __tablename__ = 'orders'
    
    id = db.Column(db.Integer, primary_key=True)
    order_number = db.Column(db.String(50), unique=True, nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'), 
                       nullable=True, index=True)
    
    # Status
    status = db.Column(SQLEnum(OrderStatus), default=OrderStatus.PENDING, 
                      nullable=False, index=True)
    payment_status = db.Column(SQLEnum(PaymentStatus), default=PaymentStatus.PENDING, 
                              nullable=False, index=True)
    
    # Customer information (stored in case user account is deleted)
    customer_email = db.Column(db.String(120), nullable=False, index=True)
    customer_name = db.Column(db.String(200))
    customer_phone = db.Column(db.String(20))
    
    # Addresses - using JSON with default
    shipping_address = db.Column(MutableDict.as_mutable(JSONEncodedDict), default=dict, nullable=False)
    billing_address = db.Column(MutableDict.as_mutable(JSONEncodedDict), default=dict, nullable=False)
    
    # Payment
    payment_method = db.Column(SQLEnum(PaymentMethod))
    payment_gateway = db.Column(db.String(50))
    transaction_id = db.Column(db.String(100), index=True)
    payment_details = db.Column(MutableDict.as_mutable(JSONEncodedDict), default=dict, nullable=False)
    
    # Totals
    subtotal = db.Column(db.Numeric(12, 2), nullable=False)
    shipping_cost = db.Column(db.Numeric(10, 2), default=0.00)
    tax_amount = db.Column(db.Numeric(10, 2), default=0.00)
    discount_amount = db.Column(db.Numeric(10, 2), default=0.00)
    total = db.Column(db.Numeric(12, 2), nullable=False)
    
    # Currency
    currency = db.Column(db.String(3), default='USD')
    exchange_rate = db.Column(db.Numeric(10, 6), default=1.0)
    
    # Shipping
    shipping_method = db.Column(db.String(100))
    tracking_number = db.Column(db.String(100))
    shipping_carrier = db.Column(db.String(50))
    estimated_delivery_start = db.Column(db.DateTime)
    estimated_delivery_end = db.Column(db.DateTime)
    delivered_at = db.Column(db.DateTime)
    
    # Notes
    customer_notes = db.Column(db.Text)
    admin_notes = db.Column(db.Text)
    cancellation_reason = db.Column(db.Text)
    
    # Relationships
    items = db.relationship('OrderItem', backref='order', lazy='dynamic',
                          cascade='all, delete-orphan', passive_deletes=True)
    payments = db.relationship('Payment', backref='order', lazy='dynamic',
                             cascade='all, delete-orphan', passive_deletes=True)
    shipments = db.relationship('Shipment', backref='order', lazy='dynamic',
                              cascade='all, delete-orphan', passive_deletes=True)
    refunds = db.relationship('Refund', backref='order', lazy='dynamic',
                            cascade='all, delete-orphan', passive_deletes=True)
    
    # Indexes and constraints
    __table_args__ = (
        Index('idx_order_user_status', 'user_id', 'status'),
        Index('idx_order_created_date', 'created_at'),
        Index('idx_order_payment_status', 'payment_status', 'created_at'),
        Index('idx_order_status_date', 'status', 'created_at'),
        Index('idx_order_customer_email', 'customer_email', 'created_at'),
        Index('idx_order_total', 'total'),
        CheckConstraint('subtotal >= 0', name='check_subtotal_positive'),
        CheckConstraint('total >= 0', name='check_total_positive'),
        CheckConstraint('shipping_cost >= 0', name='check_shipping_positive'),
        CheckConstraint('tax_amount >= 0', name='check_tax_positive'),
        CheckConstraint('discount_amount >= 0', name='check_discount_positive'),
    )
    
    @staticmethod
    def generate_order_number():
        """Generate unique order number"""
        date_str = datetime.utcnow().strftime('%Y%m%d')
        unique_str = str(uuid.uuid4().int)[:6].upper()
        return f"ORD-{date_str}-{unique_str}"
    
    def __init__(self, **kwargs):
        """Initialize with generated order number"""
        if 'order_number' not in kwargs:
            kwargs['order_number'] = self.generate_order_number()
        super().__init__(**kwargs)
    
    @property
    def item_count(self):
        return self.items.with_entities(func.sum(OrderItem.quantity)).scalar() or 0
    
    @property
    def can_be_cancelled(self):
        cancellable_statuses = {OrderStatus.PENDING, OrderStatus.CONFIRMED, OrderStatus.PROCESSING}
        return self.status in cancellable_statuses
    
    @property
    def can_be_returned(self):
        if self.status != OrderStatus.DELIVERED or not self.delivered_at:
            return False
        
        return_period = 30  # days
        days_since_delivery = (datetime.utcnow() - self.delivered_at).days
        return days_since_delivery <= return_period
    
    def calculate_totals(self):
        """Recalculate order totals"""
        subtotal = self.items.with_entities(
            func.sum(OrderItem.subtotal)
        ).scalar() or 0
        
        self.subtotal = subtotal
        self.total = subtotal + self.shipping_cost + self.tax_amount - self.discount_amount
        return self.total
    
    def update_status(self, new_status, notes=None, user_id=None):
        """Update order status"""
        old_status = self.status
        self.status = new_status
        
        if new_status == OrderStatus.DELIVERED and not self.delivered_at:
            self.delivered_at = datetime.utcnow()
        
        # Log the change
        OrderHistory.create(
            order_id=self.id,
            status=new_status,
            payment_status=self.payment_status,
            notes=notes or f"Status changed from {old_status.value} to {new_status.value}",
            created_by_id=user_id
        )
    
    def add_payment(self, amount, method, gateway, transaction_id, details=None):
        """Add payment to order"""
        payment = Payment(
            order_id=self.id,
            amount=amount,
            payment_method=method,
            payment_gateway=gateway,
            transaction_id=transaction_id,
            payment_details=details or {},
            status=PaymentStatus.PAID
        )
        
        db.session.add(payment)
        
        # Update order payment status if full amount is paid
        total_paid = self.payments.with_entities(func.sum(Payment.amount)).scalar() or 0
        if total_paid >= self.total:
            self.payment_status = PaymentStatus.PAID
        elif total_paid > 0:
            self.payment_status = PaymentStatus.PARTIALLY_REFUNDED
        
        return payment
    
    def to_dict(self, include_items=False, include_payments=False):
        data = {
            'id': self.id,
            'order_number': self.order_number,
            'user_id': self.user_id,
            'status': self.status.value,
            'payment_status': self.payment_status.value,
            'customer_email': self.customer_email,
            'customer_name': self.customer_name,
            'subtotal': float(self.subtotal),
            'shipping_cost': float(self.shipping_cost),
            'tax_amount': float(self.tax_amount),
            'discount_amount': float(self.discount_amount),
            'total': float(self.total),
            'currency': self.currency,
            'item_count': self.item_count,
            'payment_method': self.payment_method.value if self.payment_method else None,
            'shipping_method': self.shipping_method,
            'tracking_number': self.tracking_number,
            'created_at': self.created_at.isoformat(),
            'estimated_delivery_start': self.estimated_delivery_start.isoformat() if self.estimated_delivery_start else None,
            'estimated_delivery_end': self.estimated_delivery_end.isoformat() if self.estimated_delivery_end else None,
            'delivered_at': self.delivered_at.isoformat() if self.delivered_at else None,
            'can_be_cancelled': self.can_be_cancelled,
            'can_be_returned': self.can_be_returned
        }
        
        if include_items:
            data['items'] = [item.to_dict() for item in self.items.all()]
            data['shipping_address'] = self.shipping_address
            data['billing_address'] = self.billing_address
        
        if include_payments:
            data['payments'] = [payment.to_dict() for payment in self.payments.all()]
        
        return data
    
    def __repr__(self):
        return f'<Order {self.order_number} ({self.status.value})>'


class OrderItem(db.Model):
    __tablename__ = 'order_items'
    
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id', ondelete='CASCADE'), 
                        nullable=False, index=True)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id', ondelete='SET NULL'), 
                          nullable=True, index=True)
    variant_id = db.Column(db.Integer, db.ForeignKey('product_variants.id', ondelete='SET NULL'), 
                          nullable=True, index=True)
    product_name = db.Column(db.String(200), nullable=False)
    product_sku = db.Column(db.String(50))
    product_price = db.Column(db.Numeric(10, 2), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    subtotal = db.Column(db.Numeric(10, 2), nullable=False)
    
    # Store product details at time of purchase
    product_data = db.Column(MutableDict.as_mutable(JSONEncodedDict), default=dict, nullable=False)
    
    # Indexes
    __table_args__ = (
        Index('idx_order_item_order', 'order_id'),
        Index('idx_order_item_product', 'product_id'),
        CheckConstraint('quantity > 0', name='check_orderitem_quantity_positive'),
        CheckConstraint('subtotal >= 0', name='check_orderitem_subtotal_positive'),
        CheckConstraint('product_id IS NOT NULL OR variant_id IS NOT NULL', 
                       name='check_orderitem_has_product_or_variant'),
    )
    
    def to_dict(self):
        return {
            'id': self.id,
            'product_id': self.product_id,
            'variant_id': self.variant_id,
            'product_name': self.product_name,
            'product_sku': self.product_sku,
            'product_price': float(self.product_price),
            'quantity': self.quantity,
            'subtotal': float(self.subtotal),
            'product_data': self.product_data
        }
    
    def __repr__(self):
        return f'<OrderItem {self.product_sku} x{self.quantity}>'


class Payment(TimestampMixin, db.Model):
    __tablename__ = 'payments'
    
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id', ondelete='CASCADE'), 
                        nullable=False, index=True)
    amount = db.Column(db.Numeric(12, 2), nullable=False)
    currency = db.Column(db.String(3), default='USD')
    payment_method = db.Column(SQLEnum(PaymentMethod))
    payment_gateway = db.Column(db.String(50))
    transaction_id = db.Column(db.String(100), unique=True, index=True)
    payment_details = db.Column(MutableDict.as_mutable(JSONEncodedDict), default=dict, nullable=False)
    status = db.Column(SQLEnum(PaymentStatus), default=PaymentStatus.PENDING)
    processed_at = db.Column(db.DateTime)
    
    # Indexes
    __table_args__ = (
        Index('idx_payment_order_status', 'order_id', 'status'),
        Index('idx_payment_processed', 'processed_at'),
        CheckConstraint('amount > 0', name='check_payment_amount_positive'),
    )
    
    def to_dict(self):
        return {
            'id': self.id,
            'order_id': self.order_id,
            'amount': float(self.amount),
            'currency': self.currency,
            'payment_method': self.payment_method.value,
            'payment_gateway': self.payment_gateway,
            'transaction_id': self.transaction_id,
            'status': self.status.value,
            'processed_at': self.processed_at.isoformat() if self.processed_at else None,
            'created_at': self.created_at.isoformat()
        }
    
    def __repr__(self):
        return f'<Payment {self.transaction_id} ({self.status.value})>'


class Shipment(TimestampMixin, db.Model):
    __tablename__ = 'shipments'
    
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id', ondelete='CASCADE'), 
                        nullable=False, index=True)
    tracking_number = db.Column(db.String(100), unique=True, index=True)
    carrier = db.Column(db.String(50))
    service = db.Column(db.String(50))
    status = db.Column(db.String(50), default='pending')
    shipped_at = db.Column(db.DateTime)
    delivered_at = db.Column(db.DateTime)
    shipment_details = db.Column(MutableDict.as_mutable(JSONEncodedDict), default=dict, nullable=False)
    
    # Indexes
    __table_args__ = (
        Index('idx_shipment_order_status', 'order_id', 'status'),
        Index('idx_shipment_tracking', 'tracking_number'),
    )
    
    def to_dict(self):
        return {
            'id': self.id,
            'order_id': self.order_id,
            'tracking_number': self.tracking_number,
            'carrier': self.carrier,
            'service': self.service,
            'status': self.status,
            'shipped_at': self.shipped_at.isoformat() if self.shipped_at else None,
            'delivered_at': self.delivered_at.isoformat() if self.delivered_at else None,
            'created_at': self.created_at.isoformat()
        }
    
    def __repr__(self):
        return f'<Shipment {self.tracking_number}>'


class Refund(TimestampMixin, db.Model):
    __tablename__ = 'refunds'
    
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id', ondelete='CASCADE'), 
                        nullable=False, index=True)
    amount = db.Column(db.Numeric(12, 2), nullable=False)
    reason = db.Column(db.String(200))
    status = db.Column(db.String(50), default='pending')
    processed_at = db.Column(db.DateTime)
    refund_details = db.Column(MutableDict.as_mutable(JSONEncodedDict), default=dict, nullable=False)
    
    # Indexes
    __table_args__ = (
        Index('idx_refund_order_status', 'order_id', 'status'),
        CheckConstraint('amount > 0', name='check_refund_amount_positive'),
    )
    
    def to_dict(self):
        return {
            'id': self.id,
            'order_id': self.order_id,
            'amount': float(self.amount),
            'reason': self.reason,
            'status': self.status,
            'processed_at': self.processed_at.isoformat() if self.processed_at else None,
            'created_at': self.created_at.isoformat()
        }
    
    def __repr__(self):
        return f'<Refund {self.id} for Order {self.order_id}>'


class Wishlist(TimestampMixin, db.Model):
    __tablename__ = 'wishlists'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), 
                       nullable=False, index=True)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id', ondelete='CASCADE'), 
                          nullable=False, index=True)
    
    # Indexes
    __table_args__ = (
        db.UniqueConstraint('user_id', 'product_id', name='uq_wishlist_user_product'),
        Index('idx_wishlist_user_created', 'user_id', 'created_at'),
    )
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'product_id': self.product_id,
            'product': self.product.to_dict() if self.product else None,
            'created_at': self.created_at.isoformat()
        }
    
    def __repr__(self):
        return f'<Wishlist User:{self.user_id} Product:{self.product_id}>'


class Review(TimestampMixin, SoftDeleteMixin, db.Model):
    __tablename__ = 'reviews'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), 
                       nullable=False, index=True)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id', ondelete='CASCADE'), 
                          nullable=False, index=True)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id', ondelete='SET NULL'), 
                        index=True)
    rating = db.Column(db.Integer, nullable=False)
    title = db.Column(db.String(200))
    comment = db.Column(db.Text)
    is_verified_purchase = db.Column(db.Boolean, default=False, index=True)
    helpful_count = db.Column(db.Integer, default=0)
    
    # Indexes and constraints
    __table_args__ = (
        db.UniqueConstraint('user_id', 'product_id', name='uq_review_user_product'),
        Index('idx_review_product_rating', 'product_id', 'rating'),
        Index('idx_review_verified', 'is_verified_purchase', 'is_active'),
        Index('idx_review_created', 'created_at'),
        CheckConstraint('rating >= 1 AND rating <= 5', name='check_rating_range'),
    )
    
    def mark_helpful(self, increment=True):
        if increment:
            self.helpful_count += 1
        elif self.helpful_count > 0:
            self.helpful_count -= 1
    
    def to_dict(self, include_user=False):
        data = {
            'id': self.id,
            'product_id': self.product_id,
            'rating': self.rating,
            'title': self.title,
            'comment': self.comment,
            'is_verified_purchase': self.is_verified_purchase,
            'helpful_count': self.helpful_count,
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat()
        }
        
        if include_user:
            data['user'] = self.user.to_dict() if self.user else None
        
        return data
    
    def __repr__(self):
        return f'<Review Product:{self.product_id} Rating:{self.rating}/5>'


class StockHistory(TimestampMixin, UserTrackMixin, db.Model):
    __tablename__ = 'stock_history'
    
    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id', ondelete='CASCADE'), 
                          nullable=False, index=True)
    variant_id = db.Column(db.Integer, db.ForeignKey('product_variants.id', ondelete='CASCADE'), 
                          nullable=True, index=True)
    quantity_change = db.Column(db.Integer, nullable=False)
    new_quantity = db.Column(db.Integer, nullable=False)
    reason = db.Column(SQLEnum(StockChangeReason), nullable=False)
    reference_id = db.Column(db.String(100))
    notes = db.Column(db.Text)
    
    # Indexes
    __table_args__ = (
        Index('idx_stock_product_date', 'product_id', 'created_at'),
        Index('idx_stock_reason_date', 'reason', 'created_at'),
        Index('idx_stock_reference', 'reference_id'),
        CheckConstraint('product_id IS NOT NULL OR variant_id IS NOT NULL', 
                       name='check_stock_has_product_or_variant'),
    )
    
    @classmethod
    def create(cls, product_id, quantity_change, new_quantity, reason, 
               reference_id=None, notes=None, variant_id=None, created_by_id=None):
        history = cls(
            product_id=product_id,
            variant_id=variant_id,
            quantity_change=quantity_change,
            new_quantity=new_quantity,
            reason=reason,
            reference_id=reference_id,
            notes=notes,
            created_by_id=created_by_id
        )
        db.session.add(history)
        return history
    
    def to_dict(self):
        return {
            'id': self.id,
            'product_id': self.product_id,
            'variant_id': self.variant_id,
            'quantity_change': self.quantity_change,
            'new_quantity': self.new_quantity,
            'reason': self.reason.value,
            'reference_id': self.reference_id,
            'notes': self.notes,
            'created_at': self.created_at.isoformat(),
            'created_by': self.created_by.to_dict() if self.created_by else None
        }
    
    def __repr__(self):
        return f'<StockHistory Product:{self.product_id} Change:{self.quantity_change}>'


class OrderHistory(TimestampMixin, UserTrackMixin, db.Model):
    __tablename__ = 'order_history'
    
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id', ondelete='CASCADE'), 
                        nullable=False, index=True)
    status = db.Column(SQLEnum(OrderStatus))
    payment_status = db.Column(SQLEnum(PaymentStatus))
    notes = db.Column(db.Text)
    
    # Indexes
    __table_args__ = (
        Index('idx_order_history_order_date', 'order_id', 'created_at'),
        Index('idx_order_history_status', 'status'),
    )
    
    @classmethod
    def create(cls, order_id, status=None, payment_status=None, notes=None, created_by_id=None):
        entry = cls(
            order_id=order_id,
            status=status,
            payment_status=payment_status,
            notes=notes,
            created_by_id=created_by_id
        )
        db.session.add(entry)
        return entry
    
    def to_dict(self):
        return {
            'id': self.id,
            'order_id': self.order_id,
            'status': self.status.value if self.status else None,
            'payment_status': self.payment_status.value if self.payment_status else None,
            'notes': self.notes,
            'created_at': self.created_at.isoformat(),
            'created_by': self.created_by.to_dict() if self.created_by else None
        }
    
    def __repr__(self):
        return f'<OrderHistory Order:{self.order_id}>'


class Notification(TimestampMixin, SoftDeleteMixin, db.Model):
    __tablename__ = 'notifications'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), 
                       nullable=False, index=True)
    notification_type = db.Column(SQLEnum(NotificationType), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    message = db.Column(db.Text, nullable=False)
    data = db.Column(MutableDict.as_mutable(JSONEncodedDict), default=dict, nullable=False)
    is_read = db.Column(db.Boolean, default=False, index=True)
    read_at = db.Column(db.DateTime)
    
    # Indexes
    __table_args__ = (
        Index('idx_notification_user_read', 'user_id', 'is_read'),
        Index('idx_notification_created', 'created_at'),
    )
    
    def mark_as_read(self):
        self.is_read = True
        self.read_at = datetime.utcnow()
    
    def to_dict(self):
        return {
            'id': self.id,
            'notification_type': self.notification_type.value,
            'title': self.title,
            'message': self.message,
            'data': self.data,
            'is_read': self.is_read,
            'read_at': self.read_at.isoformat() if self.read_at else None,
            'created_at': self.created_at.isoformat()
        }
    
    def __repr__(self):
        return f'<Notification {self.id} for User {self.user_id}>'


class UserPaymentMethod(TimestampMixin, SoftDeleteMixin, db.Model):
    __tablename__ = 'user_payment_methods'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), 
                       nullable=False, index=True)
    payment_method = db.Column(SQLEnum(PaymentMethod), nullable=False)
    is_default = db.Column(db.Boolean, default=False, index=True)
    token = db.Column(db.String(200))  # Payment gateway token
    last_four = db.Column(db.String(4))
    expiry_month = db.Column(db.Integer)
    expiry_year = db.Column(db.Integer)
    card_brand = db.Column(db.String(50))
    payment_details = db.Column(MutableDict.as_mutable(JSONEncodedDict), default=dict, nullable=False)
    
    # Indexes
    __table_args__ = (
        Index('idx_user_payment_method_user', 'user_id', 'is_active'),
        db.UniqueConstraint('user_id', 'token', name='uq_user_payment_token'),
    )
    
    def to_dict(self, include_sensitive=False):
        data = {
            'id': self.id,
            'payment_method': self.payment_method.value,
            'is_default': self.is_default,
            'card_brand': self.card_brand,
            'last_four': self.last_four,
            'expiry_month': self.expiry_month,
            'expiry_year': self.expiry_year,
            'is_active': self.is_active
        }
        
        if include_sensitive:
            data['token'] = self.token
        
        return data
    
    def __repr__(self):
        return f'<UserPaymentMethod {self.id} for User {self.user_id}>'


class WalletTransaction(TimestampMixin, db.Model):
    __tablename__ = 'wallet_transactions'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), 
                       nullable=False, index=True)
    amount = db.Column(db.Numeric(12, 2), nullable=False)
    transaction_type = db.Column(db.String(20), nullable=False)  # credit/debit
    balance_before = db.Column(db.Numeric(12, 2), nullable=False)
    balance_after = db.Column(db.Numeric(12, 2), nullable=False)
    currency = db.Column(db.String(3), default='USD')
    reason = db.Column(db.String(100), nullable=False)
    reference_id = db.Column(db.String(100), index=True)
    transaction_details = db.Column(MutableDict.as_mutable(JSONEncodedDict), default=dict, nullable=False)
    
    # Indexes
    __table_args__ = (
        Index('idx_wallet_transaction_user_date', 'user_id', 'created_at'),
        Index('idx_wallet_transaction_reference', 'reference_id'),
        CheckConstraint('amount > 0', name='check_wallet_amount_positive'),
        CheckConstraint("transaction_type IN ('credit', 'debit')", 
                       name='check_wallet_transaction_type'),
    )
    
    def to_dict(self):
        return {
            'id': self.id,
            'amount': float(self.amount),
            'transaction_type': self.transaction_type,
            'balance_before': float(self.balance_before),
            'balance_after': float(self.balance_after),
            'currency': self.currency,
            'reason': self.reason,
            'reference_id': self.reference_id,
            'created_at': self.created_at.isoformat()
        }
    
    def __repr__(self):
        return f'<WalletTransaction {self.id} {self.transaction_type} {self.amount}>'


# ==================== BUSINESS LOGIC FUNCTIONS ====================
def create_order_from_cart(user, shipping_address, billing_address, payment_method, 
                          shipping_method=None, customer_notes=None):
    """
    Create an order from user's cart items
    """
    # Get cart items with products
    cart_items = CartItem.query.filter_by(user_id=user.id).all()
    
    if not cart_items:
        raise ValueError('Cart is empty')
    
    # Validate all items are available
    for item in cart_items:
        if not item.is_available():
            raise ValueError(f"{item.item.name} is no longer available in the requested quantity")
    
    # Create order
    order = Order(
        user_id=user.id,
        customer_email=user.email,
        customer_name=user.get_full_name(),
        customer_phone=user.phone,
        shipping_address=shipping_address,
        billing_address=billing_address,
        payment_method=payment_method,
        shipping_method=shipping_method,
        customer_notes=customer_notes,
        currency=user.currency
    )
    
    db.session.add(order)
    db.session.flush()  # Get order ID without committing
    
    subtotal = 0
    
    # Process each cart item
    for cart_item in cart_items:
        if cart_item.variant_id:
            item = cart_item.variant
            product = item.product
        else:
            item = cart_item.product
            product = item
        
        # Create order item
        order_item = OrderItem(
            order_id=order.id,
            product_id=cart_item.product_id,
            variant_id=cart_item.variant_id,
            product_name=item.name,
            product_sku=item.sku,
            product_price=item.final_price,
            quantity=cart_item.quantity,
            subtotal=cart_item.subtotal,
            product_data={
                'product': product.to_dict(include_details=True),
                'variant': item.to_dict() if cart_item.variant_id else None,
                'customizations': cart_item.customizations
            }
        )
        
        db.session.add(order_item)
        
        # Update stock
        if cart_item.variant_id:
            cart_item.variant.stock_quantity -= cart_item.quantity
            cart_item.variant.in_stock = cart_item.variant.stock_quantity > 0
        else:
            cart_item.product.stock_quantity -= cart_item.quantity
            cart_item.product.in_stock = cart_item.product.stock_quantity > 0
        
        # Log stock change
        StockHistory.create(
            product_id=cart_item.product_id,
            variant_id=cart_item.variant_id,
            quantity_change=-cart_item.quantity,
            new_quantity=cart_item.item.stock_quantity,
            reason=StockChangeReason.PURCHASE,
            reference_id=order.order_number,
            notes=f"Order {order.order_number}"
        )
        
        # Update product statistics
        product.increment_purchases(cart_item.quantity)
        
        subtotal += cart_item.subtotal
    
    # Calculate totals
    order.subtotal = subtotal
    order.total = subtotal + order.shipping_cost + order.tax_amount - order.discount_amount
    
    # Clear cart
    CartItem.query.filter_by(user_id=user.id).delete()
    
    # Create order history entry
    OrderHistory.create(
        order_id=order.id,
        status=order.status,
        payment_status=order.payment_status,
        notes='Order created from cart',
        created_by_id=user.id
    )
    
    # Create notification
    notification = Notification(
        user_id=user.id,
        notification_type=NotificationType.ORDER,
        title='Order Created',
        message=f'Your order {order.order_number} has been created successfully.',
        data={'order_id': order.id, 'order_number': order.order_number}
    )
    db.session.add(notification)
    
    db.session.commit()
    return order


def process_order_payment(order, payment_gateway, transaction_id, payment_details=None):
    """
    Process payment for an order
    """
    if order.payment_status == PaymentStatus.PAID:
        raise ValueError('Order is already paid')
    
    payment = Payment(
        order_id=order.id,
        amount=order.total,
        currency=order.currency,
        payment_method=order.payment_method,
        payment_gateway=payment_gateway,
        transaction_id=transaction_id,
        payment_details=payment_details or {},
        status=PaymentStatus.PAID,
        processed_at=datetime.utcnow()
    )
    
    db.session.add(payment)
    
    # Update order status
    order.payment_status = PaymentStatus.PAID
    if order.status == OrderStatus.PENDING:
        order.status = OrderStatus.CONFIRMED
    
    # Create order history
    OrderHistory.create(
        order_id=order.id,
        status=order.status,
        payment_status=order.payment_status,
        notes=f'Payment processed via {payment_gateway}',
        created_by_id=order.user_id
    )
    
    # Create notification
    notification = Notification(
        user_id=order.user_id,
        notification_type=NotificationType.PAYMENT,
        title='Payment Successful',
        message=f'Payment for order {order.order_number} has been processed successfully.',
        data={'order_id': order.id, 'order_number': order.order_number, 'amount': float(order.total)}
    )
    db.session.add(notification)
    
    db.session.commit()
    return payment


def cancel_order(order, reason, user_id=None):
    """
    Cancel an order
    """
    if not order.can_be_cancelled:
        raise ValueError('Order cannot be cancelled')
    
    # Restock items
    for item in order.items.all():
        if item.product_id:
            product = Product.query.get(item.product_id)
            if product:
                product.stock_quantity += item.quantity
                product.in_stock = product.stock_quantity > 0
                
                # Log stock change
                StockHistory.create(
                    product_id=item.product_id,
                    variant_id=item.variant_id,
                    quantity_change=item.quantity,
                    new_quantity=product.stock_quantity,
                    reason=StockChangeReason.RETURN,
                    reference_id=order.order_number,
                    notes=f'Order {order.order_number} cancelled',
                    created_by_id=user_id
                )
    
    # Update order status
    order.status = OrderStatus.CANCELLED
    order.cancellation_reason = reason
    
    # Create order history
    OrderHistory.create(
        order_id=order.id,
        status=order.status,
        payment_status=order.payment_status,
        notes=f'Order cancelled: {reason}',
        created_by_id=user_id
    )
    
    # Create notification
    notification = Notification(
        user_id=order.user_id,
        notification_type=NotificationType.ORDER,
        title='Order Cancelled',
        message=f'Your order {order.order_number} has been cancelled.',
        data={'order_id': order.id, 'order_number': order.order_number, 'reason': reason}
    )
    db.session.add(notification)
    
    db.session.commit()


# ==================== EVENT LISTENERS ====================
@event.listens_for(Product.stock_quantity, 'set')
def update_product_stock_status(target, value, oldvalue, initiator):
    """Update in_stock status when product stock quantity changes"""
    if value is not None:
        target.in_stock = value > 0


@event.listens_for(ProductVariant.stock_quantity, 'set')
def update_variant_stock_status(target, value, oldvalue, initiator):
    """Update in_stock status when variant stock quantity changes"""
    if value is not None:
        target.in_stock = value > 0


@event.listens_for(Order.status, 'set')
def log_order_status_change(target, value, oldvalue, initiator):
    """Log order status changes automatically"""
    if oldvalue is not None and value != oldvalue:
        OrderHistory.create(
            order_id=target.id,
            status=value,
            payment_status=target.payment_status,
            notes=f'Status changed from {oldvalue.value} to {value.value}'
        )


# ==================== QUERY HELPERS ====================
def get_user_orders(user_id, page=1, per_page=20, status=None):
    """Get paginated orders for a user"""
    query = Order.query.filter_by(user_id=user_id, is_active=True)
    
    if status:
        query = query.filter_by(status=status)
    
    return query.order_by(Order.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )


def get_recent_orders(limit=10, days=None):
    """Get recent orders"""
    query = Order.query.filter_by(is_active=True)
    
    if days:
        cutoff_date = datetime.utcnow() - timedelta(days=days)
        query = query.filter(Order.created_at >= cutoff_date)
    
    return query.order_by(Order.created_at.desc()).limit(limit).all()


def get_low_stock_products(threshold=None):
    """Get products with low stock"""
    query = Product.query.filter(
        Product.is_active == True,
        Product.in_stock == True
    )
    
    if threshold:
        query = query.filter(Product.stock_quantity <= threshold)
    else:
        query = query.filter(Product.stock_quantity <= Product.low_stock_threshold)
    
    return query.order_by(Product.stock_quantity.asc()).all()


def search_products(query, category_id=None, brand_id=None, min_price=None, max_price=None, 
                   in_stock_only=True, page=1, per_page=20):
    """Advanced product search"""
    search_query = Product.query.filter(Product.is_active == True)
    
    if query:
        search_query = search_query.filter(
            db.or_(
                Product.name.ilike(f'%{query}%'),
                Product.description.ilike(f'%{query}%'),
                Product.sku.ilike(f'%{query}%')
            )
        )
    
    if category_id:
        search_query = search_query.filter_by(category_id=category_id)
    
    if brand_id:
        search_query = search_query.filter_by(brand_id=brand_id)
    
    if min_price is not None:
        search_query = search_query.filter(Product.price >= min_price)
    
    if max_price is not None:
        search_query = search_query.filter(Product.price <= max_price)
    
    if in_stock_only:
        search_query = search_query.filter_by(in_stock=True)
    
    return search_query.order_by(
        Product.is_featured.desc(),
        Product.is_bestseller.desc(),
        Product.created_at.desc()
    ).paginate(page=page, per_page=per_page, error_out=False)


# ==================== SERIALIZATION HELPERS ====================
def model_to_dict(model, exclude=None, include=None):
    """Convert model instance to dictionary"""
    if exclude is None:
        exclude = []
    if include is None:
        include = []
    
    result = {}
    
    # Handle special cases
    if hasattr(model, 'to_dict'):
        return model.to_dict()
    
    for column in model.__table__.columns:
        if column.name in exclude:
            continue
        
        if include and column.name not in include:
            continue
        
        value = getattr(model, column.name)
        
        # Handle special types
        if isinstance(value, datetime):
            value = value.isoformat()
        elif isinstance(value, Enum):
            value = value.value
        elif isinstance(value, decimal.Decimal):
            value = float(value)
        elif value is None:
            value = None
        
        result[column.name] = value
    
    return result


# ==================== PAGINATION CLASS ====================
class PaginatedResponse:
    """Standardized pagination response"""
    
    @staticmethod
    def paginate(query, page=1, per_page=20):
        """Paginate a query"""
        return query.paginate(page=page, per_page=per_page, error_out=False)
    
    @staticmethod
    def to_dict(paginated_query, serializer=None):
        """Convert paginated query to dictionary"""
        if serializer is None:
            serializer = lambda x: model_to_dict(x)
        
        return {
            'items': [serializer(item) for item in paginated_query.items],
            'pagination': {
                'page': paginated_query.page,
                'per_page': paginated_query.per_page,
                'total': paginated_query.total,
                'pages': paginated_query.pages,
                'has_next': paginated_query.has_next,
                'has_prev': paginated_query.has_prev,
                'next_num': paginated_query.next_num,
                'prev_num': paginated_query.prev_num
            }
        }