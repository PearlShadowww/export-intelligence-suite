"""
Client-related models for the Export Software Suite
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


class ClientStatusEnum(str, Enum):
    """Client status enumeration"""
    ACTIVE = "active"
    INACTIVE = "inactive"
    PENDING_APPROVAL = "pending_approval"
    SUSPENDED = "suspended"
    BLACKLISTED = "blacklisted"


class ClientTypeEnum(str, Enum):
    """Client type enumeration"""
    INDIVIDUAL = "individual"
    SMALL_BUSINESS = "small_business"
    CORPORATION = "corporation"
    GOVERNMENT = "government"
    NON_PROFIT = "non_profit"


class InteractionTypeEnum(str, Enum):
    """Client interaction type enumeration"""
    PHONE_CALL = "phone_call"
    EMAIL = "email"
    MEETING = "meeting"
    ORDER_PLACED = "order_placed"
    COMPLAINT = "complaint"
    INQUIRY = "inquiry"
    PAYMENT = "payment"
    SUPPORT = "support"


class PaymentTermsEnum(str, Enum):
    """Payment terms enumeration"""
    NET_15 = "net_15"
    NET_30 = "net_30"
    NET_45 = "net_45"
    NET_60 = "net_60"
    COD = "cod"
    PREPAID = "prepaid"
    CREDIT_CARD = "credit_card"


class Client(BaseModel, MetadataMixin):
    """
    Client/Customer entity for managing business relationships
    """
    __tablename__ = 'clients'
    
    # Basic client information
    client_code = Column(
        String(50),
        unique=True,
        nullable=False,
        doc="Unique client identification code"
    )
    
    company_name = Column(
        String(200),
        doc="Company name (for business clients)"
    )
    
    first_name = Column(
        String(100),
        doc="First name (for individual clients)"
    )
    
    last_name = Column(
        String(100),
        doc="Last name (for individual clients)"
    )
    
    display_name = Column(
        String(200),
        nullable=False,
        doc="Display name for the client"
    )
    
    client_type = Column(
        SQLEnum(ClientTypeEnum),
        default=ClientTypeEnum.INDIVIDUAL,
        nullable=False,
        doc="Type of client"
    )
    
    status = Column(
        SQLEnum(ClientStatusEnum),
        default=ClientStatusEnum.PENDING_APPROVAL,
        nullable=False,
        doc="Current client status"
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
    
    mobile = Column(
        String(50),
        doc="Mobile phone number"
    )
    
    website = Column(
        String(255),
        doc="Company website URL"
    )
    
    # Address information
    billing_address_line1 = Column(
        String(255),
        doc="Billing address line 1"
    )
    
    billing_address_line2 = Column(
        String(255),
        doc="Billing address line 2"
    )
    
    billing_city = Column(
        String(100),
        doc="Billing city"
    )
    
    billing_state_province = Column(
        String(100),
        doc="Billing state or province"
    )
    
    billing_postal_code = Column(
        String(20),
        doc="Billing postal or ZIP code"
    )
    
    billing_country = Column(
        String(100),
        doc="Billing country"
    )
    
    # Shipping address (if different from billing)
    shipping_address_line1 = Column(
        String(255),
        doc="Shipping address line 1"
    )
    
    shipping_address_line2 = Column(
        String(255),
        doc="Shipping address line 2"
    )
    
    shipping_city = Column(
        String(100),
        doc="Shipping city"
    )
    
    shipping_state_province = Column(
        String(100),
        doc="Shipping state or province"
    )
    
    shipping_postal_code = Column(
        String(20),
        doc="Shipping postal or ZIP code"
    )
    
    shipping_country = Column(
        String(100),
        doc="Shipping country"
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
    
    # Financial information
    credit_limit = Column(
        Numeric(15, 2),
        default=Decimal('0.00'),
        doc="Credit limit for this client"
    )
    
    payment_terms = Column(
        SQLEnum(PaymentTermsEnum),
        default=PaymentTermsEnum.NET_30,
        doc="Default payment terms"
    )
    
    # Performance metrics
    total_orders = Column(
        Integer,
        default=0,
        doc="Total number of orders from this client"
    )
    
    total_value = Column(
        Numeric(15, 2),
        default=Decimal('0.00'),
        doc="Total value of orders from this client"
    )
    
    average_order_value = Column(
        Numeric(15, 2),
        default=Decimal('0.00'),
        doc="Average order value"
    )
    
    # Dates
    first_order_date = Column(
        DateTime,
        doc="Date of first order from this client"
    )
    
    last_order_date = Column(
        DateTime,
        doc="Date of last order from this client"
    )
    
    # Relationships
    contacts = relationship("ClientContact", back_populates="client", cascade="all, delete-orphan")
    history = relationship("ClientHistory", back_populates="client", cascade="all, delete-orphan")
    orders = relationship("Order", back_populates="client")
    
    # Indexes
    __table_args__ = (
        Index('idx_client_code', 'client_code'),
        Index('idx_client_company_name', 'company_name'),
        Index('idx_client_display_name', 'display_name'),
        Index('idx_client_status', 'status'),
        Index('idx_client_type', 'client_type'),
        Index('idx_client_email', 'email'),
    )
    
    @validates('email')
    def validate_email(self, key, email):
        """Basic email validation"""
        if email and '@' not in email:
            raise ValueError("Invalid email format")
        return email.lower() if email else email
    
    @validates('credit_limit')
    def validate_credit_limit(self, key, limit):
        """Validate credit limit is non-negative"""
        if limit is not None and limit < 0:
            raise ValueError("Credit limit cannot be negative")
        return limit
    
    @property
    def full_name(self) -> str:
        """Get full name for individual clients"""
        if self.client_type == ClientTypeEnum.INDIVIDUAL:
            return f"{self.first_name or ''} {self.last_name or ''}".strip()
        return self.company_name or self.display_name
    
    def update_performance_metrics(self, order_count: int = None, order_value: Decimal = None):
        """Update client performance metrics"""
        if order_count is not None:
            self.total_orders += order_count
        if order_value is not None:
            self.total_value += order_value
            if self.total_orders > 0:
                self.average_order_value = self.total_value / self.total_orders


class ClientContact(BaseModel):
    """
    Contact persons for clients
    """
    __tablename__ = 'client_contacts'
    
    # Client reference
    client_id = Column(
        UUID(as_uuid=True),
        ForeignKey('clients.id'),
        nullable=False,
        doc="Reference to the client"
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
    
    department = Column(
        String(100),
        doc="Department or division"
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
    
    is_decision_maker = Column(
        Boolean,
        default=False,
        doc="Whether this person can make purchasing decisions"
    )
    
    # Relationships
    client = relationship("Client", back_populates="contacts")
    
    # Indexes
    __table_args__ = (
        Index('idx_client_contact_client', 'client_id'),
        Index('idx_client_contact_primary', 'is_primary'),
        Index('idx_client_contact_decision_maker', 'is_decision_maker'),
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


class ClientHistory(BaseModel):
    """
    Client interaction and communication history
    """
    __tablename__ = 'client_history'
    
    # Client reference
    client_id = Column(
        UUID(as_uuid=True),
        ForeignKey('clients.id'),
        nullable=False,
        doc="Reference to the client"
    )
    
    # Interaction details
    interaction_type = Column(
        SQLEnum(InteractionTypeEnum),
        nullable=False,
        doc="Type of interaction"
    )
    
    subject = Column(
        String(200),
        nullable=False,
        doc="Subject or title of the interaction"
    )
    
    description = Column(
        Text,
        doc="Detailed description of the interaction"
    )
    
    # Interaction metadata
    interaction_date = Column(
        DateTime,
        nullable=False,
        doc="Date and time of the interaction"
    )
    
    duration_minutes = Column(
        Integer,
        doc="Duration of the interaction in minutes"
    )
    
    # Follow-up information
    follow_up_required = Column(
        Boolean,
        default=False,
        doc="Whether follow-up is required"
    )
    
    follow_up_date = Column(
        DateTime,
        doc="Scheduled follow-up date"
    )
    
    follow_up_notes = Column(
        Text,
        doc="Notes for follow-up"
    )
    
    # Outcome
    outcome = Column(
        String(200),
        doc="Outcome or result of the interaction"
    )
    
    # Relationships
    client = relationship("Client", back_populates="history")
    
    # Indexes
    __table_args__ = (
        Index('idx_client_history_client', 'client_id'),
        Index('idx_client_history_type', 'interaction_type'),
        Index('idx_client_history_date', 'interaction_date'),
        Index('idx_client_history_follow_up', 'follow_up_required'),
    )