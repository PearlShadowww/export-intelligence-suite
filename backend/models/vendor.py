"""
Vendor-related models for the Export Software Suite
"""
import uuid
from decimal import Decimal
from enum import Enum
from typing import Optional
from sqlalchemy import (
    Column, String, Text, Numeric, Integer, DateTime, Boolean,
    ForeignKey, Enum as SQLEnum, Index
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship, validates
from backend.models.base import BaseModel, MetadataMixin


class VendorStatusEnum(str, Enum):
    """Vendor status enumeration"""
    ACTIVE = "active"
    INACTIVE = "inactive"
    PENDING_APPROVAL = "pending_approval"
    SUSPENDED = "suspended"
    BLACKLISTED = "blacklisted"


class VendorTypeEnum(str, Enum):
    """Vendor type enumeration"""
    MANUFACTURER = "manufacturer"
    DISTRIBUTOR = "distributor"
    WHOLESALER = "wholesaler"
    SUPPLIER = "supplier"
    SERVICE_PROVIDER = "service_provider"


class ContactTypeEnum(str, Enum):
    """Contact type enumeration"""
    PRIMARY = "primary"
    SALES = "sales"
    TECHNICAL = "technical"
    BILLING = "billing"
    SUPPORT = "support"


class Vendor(BaseModel, MetadataMixin):
    """
    Vendor/Supplier entity for managing business relationships
    """
    __tablename__ = 'vendors'
    
    # Basic vendor information
    vendor_code = Column(
        String(50),
        unique=True,
        nullable=False,
        doc="Unique vendor identification code"
    )
    
    company_name = Column(
        String(200),
        nullable=False,
        doc="Official company name"
    )
    
    display_name = Column(
        String(200),
        doc="Display name for the vendor"
    )
    
    vendor_type = Column(
        SQLEnum(VendorTypeEnum),
        default=VendorTypeEnum.SUPPLIER,
        nullable=False,
        doc="Type of vendor"
    )
    
    status = Column(
        SQLEnum(VendorStatusEnum),
        default=VendorStatusEnum.PENDING_APPROVAL,
        nullable=False,
        doc="Current vendor status"
    )
    
    # Contact information
    email = Column(
        String(255),
        doc="Primary email address"
    )
    
    phone = Column(
        String(50),
        doc="Primary phone number"
    )
    
    website = Column(
        String(255),
        doc="Company website URL"
    )
    
    # Address information
    address_line1 = Column(
        String(255),
        doc="Address line 1"
    )
    
    address_line2 = Column(
        String(255),
        doc="Address line 2"
    )
    
    city = Column(
        String(100),
        doc="City"
    )
    
    state_province = Column(
        String(100),
        doc="State or province"
    )
    
    postal_code = Column(
        String(20),
        doc="Postal or ZIP code"
    )
    
    country = Column(
        String(100),
        doc="Country"
    )
    
    # Business information
    tax_id = Column(
        String(50),
        doc="Tax identification number"
    )
    
    registration_number = Column(
        String(100),
        doc="Business registration number"
    )
    
    # Performance metrics
    rating = Column(
        Numeric(3, 2),
        doc="Vendor rating (0.00 to 5.00)"
    )
    
    total_orders = Column(
        Integer,
        default=0,
        doc="Total number of orders placed with this vendor"
    )
    
    total_value = Column(
        Numeric(15, 2),
        default=Decimal('0.00'),
        doc="Total value of orders placed with this vendor"
    )
    
    # Dates
    established_date = Column(
        DateTime,
        doc="Date when business relationship was established"
    )
    
    last_order_date = Column(
        DateTime,
        doc="Date of last order placed with this vendor"
    )
    
    # Relationships
    contacts = relationship("VendorContact", back_populates="vendor", cascade="all, delete-orphan")
    products = relationship("VendorProduct", back_populates="vendor", cascade="all, delete-orphan")
    
    # Indexes
    __table_args__ = (
        Index('idx_vendor_code', 'vendor_code'),
        Index('idx_vendor_company_name', 'company_name'),
        Index('idx_vendor_status', 'status'),
        Index('idx_vendor_type', 'vendor_type'),
    )
    
    @validates('email')
    def validate_email(self, key, email):
        """Basic email validation"""
        if email and '@' not in email:
            raise ValueError("Invalid email format")
        return email.lower() if email else email
    
    @validates('rating')
    def validate_rating(self, key, rating):
        """Validate rating is between 0 and 5"""
        if rating is not None and (rating < 0 or rating > 5):
            raise ValueError("Rating must be between 0.00 and 5.00")
        return rating
    
    def update_performance_metrics(self, order_count: int = None, order_value: Decimal = None):
        """Update vendor performance metrics"""
        if order_count is not None:
            self.total_orders += order_count
        if order_value is not None:
            self.total_value += order_value


class VendorContact(BaseModel):
    """
    Contact persons for vendors
    """
    __tablename__ = 'vendor_contacts'
    
    # Vendor reference
    vendor_id = Column(
        UUID(as_uuid=True),
        ForeignKey('vendors.id'),
        nullable=False,
        doc="Reference to the vendor"
    )
    
    # Contact information
    first_name = Column(
        String(100),
        nullable=False,
        doc="Contact person's first name"
    )
    
    last_name = Column(
        String(100),
        nullable=False,
        doc="Contact person's last name"
    )
    
    title = Column(
        String(100),
        doc="Job title or position"
    )
    
    contact_type = Column(
        SQLEnum(ContactTypeEnum),
        default=ContactTypeEnum.PRIMARY,
        nullable=False,
        doc="Type of contact"
    )
    
    # Contact details
    email = Column(
        String(255),
        doc="Email address"
    )
    
    phone = Column(
        String(50),
        doc="Phone number"
    )
    
    mobile = Column(
        String(50),
        doc="Mobile phone number"
    )
    
    # Status
    is_primary = Column(
        Boolean,
        default=False,
        doc="Whether this is the primary contact"
    )
    
    # Relationships
    vendor = relationship("Vendor", back_populates="contacts")
    
    # Indexes
    __table_args__ = (
        Index('idx_vendor_contact_vendor', 'vendor_id'),
        Index('idx_vendor_contact_type', 'contact_type'),
        Index('idx_vendor_contact_primary', 'is_primary'),
    )
    
    @validates('email')
    def validate_email(self, key, email):
        """Basic email validation"""
        if email and '@' not in email:
            raise ValueError("Invalid email format")
        return email.lower() if email else email
    
    @property
    def full_name(self) -> str:
        """Get full name of the contact"""
        return f"{self.first_name} {self.last_name}".strip()


class VendorProduct(BaseModel):
    """
    Products offered by vendors with pricing information
    """
    __tablename__ = 'vendor_products'
    
    # Vendor reference
    vendor_id = Column(
        UUID(as_uuid=True),
        ForeignKey('vendors.id'),
        nullable=False,
        doc="Reference to the vendor"
    )
    
    # Product reference
    product_id = Column(
        UUID(as_uuid=True),
        ForeignKey('products.id'),
        nullable=False,
        doc="Reference to the product"
    )
    
    # Vendor-specific product information
    vendor_product_code = Column(
        String(100),
        doc="Vendor's internal product code"
    )
    
    vendor_product_name = Column(
        String(200),
        doc="Vendor's name for the product"
    )
    
    # Pricing information
    unit_price = Column(
        Numeric(15, 2),
        nullable=False,
        doc="Current unit price from this vendor"
    )
    
    currency = Column(
        String(3),
        default='USD',
        nullable=False,
        doc="Currency for the price"
    )
    
    minimum_order_quantity = Column(
        Integer,
        default=1,
        doc="Minimum order quantity"
    )
    
    # Availability
    is_available = Column(
        Boolean,
        default=True,
        doc="Whether the product is currently available from this vendor"
    )
    
    lead_time_days = Column(
        Integer,
        doc="Lead time in days for this product"
    )
    
    stock_quantity = Column(
        Integer,
        doc="Available stock quantity"
    )
    
    # Dates
    price_effective_date = Column(
        DateTime,
        doc="Date when the current price became effective"
    )
    
    last_updated_date = Column(
        DateTime,
        doc="Date when product information was last updated"
    )
    
    # Relationships
    vendor = relationship("Vendor", back_populates="products")
    product = relationship("Product", back_populates="vendor_products")
    
    # Indexes
    __table_args__ = (
        Index('idx_vendor_product_vendor', 'vendor_id'),
        Index('idx_vendor_product_product', 'product_id'),
        Index('idx_vendor_product_available', 'is_available'),
        Index('idx_vendor_product_price', 'unit_price'),
    )
    
    @validates('unit_price')
    def validate_unit_price(self, key, price):
        """Validate unit price is non-negative"""
        if price is not None and price < 0:
            raise ValueError("Unit price cannot be negative")
        return price
    
    @validates('minimum_order_quantity')
    def validate_minimum_order_quantity(self, key, quantity):
        """Validate minimum order quantity is positive"""
        if quantity is not None and quantity <= 0:
            raise ValueError("Minimum order quantity must be positive")
        return quantity
    
    @validates('currency')
    def validate_currency(self, key, currency):
        """Validate currency code format"""
        if currency and len(currency) != 3:
            raise ValueError("Currency code must be 3 characters")
        return currency.upper() if currency else currency