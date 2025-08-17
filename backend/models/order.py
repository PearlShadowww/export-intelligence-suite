"""
Order-related models for the Export Software Suite
"""
import uuid
from decimal import Decimal
from enum import Enum
from typing import Optional, List
from sqlalchemy import (
    Column, String, Text, Numeric, Integer, DateTime, 
    ForeignKey, Enum as SQLEnum, Index
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship, validates
from backend.models.base import BaseModel, MetadataMixin


class OrderStatusEnum(str, Enum):
    """Order status enumeration"""
    DRAFT = "draft"
    PENDING = "pending"
    CONFIRMED = "confirmed"
    IN_PROGRESS = "in_progress"
    SHIPPED = "shipped"
    DELIVERED = "delivered"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    ON_HOLD = "on_hold"


class OrderPriorityEnum(str, Enum):
    """Order priority enumeration"""
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"


class Order(BaseModel, MetadataMixin):
    """
    Core order entity representing export orders
    """
    __tablename__ = 'orders'
    
    # Basic order information
    order_number = Column(
        String(50), 
        unique=True, 
        nullable=False,
        doc="Unique order number for tracking"
    )
    
    title = Column(
        String(200), 
        nullable=False,
        doc="Order title or description"
    )
    
    description = Column(
        Text,
        doc="Detailed order description"
    )
    
    # Status and priority
    status = Column(
        SQLEnum(OrderStatusEnum),
        default=OrderStatusEnum.DRAFT,
        nullable=False,
        doc="Current order status"
    )
    
    priority = Column(
        SQLEnum(OrderPriorityEnum),
        default=OrderPriorityEnum.NORMAL,
        nullable=False,
        doc="Order priority level"
    )
    
    # Financial information
    total_amount = Column(
        Numeric(15, 2),
        default=Decimal('0.00'),
        nullable=False,
        doc="Total order amount in base currency"
    )
    
    currency = Column(
        String(3),
        default='USD',
        nullable=False,
        doc="Currency code (ISO 4217)"
    )
    
    # Relationships
    client_id = Column(
        UUID(as_uuid=True),
        ForeignKey('clients.id'),
        nullable=False,
        doc="Reference to the client placing the order"
    )
    
    # Dates
    order_date = Column(
        DateTime,
        nullable=False,
        doc="Date when the order was placed"
    )
    
    expected_delivery_date = Column(
        DateTime,
        doc="Expected delivery date"
    )
    
    actual_delivery_date = Column(
        DateTime,
        doc="Actual delivery date"
    )
    
    # Relationships
    client = relationship("Client", back_populates="orders")
    order_items = relationship("OrderItem", back_populates="order", cascade="all, delete-orphan")
    order_statuses = relationship("OrderStatus", back_populates="order", cascade="all, delete-orphan")
    order_documents = relationship("OrderDocument", back_populates="order", cascade="all, delete-orphan")
    
    # Indexes for performance
    __table_args__ = (
        Index('idx_order_number', 'order_number'),
        Index('idx_order_status', 'status'),
        Index('idx_order_client', 'client_id'),
        Index('idx_order_date', 'order_date'),
    )
    
    @validates('currency')
    def validate_currency(self, key, currency):
        """Validate currency code format"""
        if currency and len(currency) != 3:
            raise ValueError("Currency code must be 3 characters")
        return currency.upper() if currency else currency
    
    @validates('total_amount')
    def validate_total_amount(self, key, amount):
        """Validate total amount is non-negative"""
        if amount is not None and amount < 0:
            raise ValueError("Total amount cannot be negative")
        return amount
    
    def calculate_total(self):
        """Calculate total amount from order items"""
        total = Decimal('0.00')
        for item in self.order_items:
            if item.subtotal:
                total += item.subtotal
        self.total_amount = total
        return total
    
    def can_transition_to(self, new_status: OrderStatusEnum) -> bool:
        """Check if order can transition to new status"""
        valid_transitions = {
            OrderStatusEnum.DRAFT: [OrderStatusEnum.PENDING, OrderStatusEnum.CANCELLED],
            OrderStatusEnum.PENDING: [OrderStatusEnum.CONFIRMED, OrderStatusEnum.CANCELLED, OrderStatusEnum.ON_HOLD],
            OrderStatusEnum.CONFIRMED: [OrderStatusEnum.IN_PROGRESS, OrderStatusEnum.CANCELLED, OrderStatusEnum.ON_HOLD],
            OrderStatusEnum.IN_PROGRESS: [OrderStatusEnum.SHIPPED, OrderStatusEnum.ON_HOLD],
            OrderStatusEnum.SHIPPED: [OrderStatusEnum.DELIVERED],
            OrderStatusEnum.DELIVERED: [OrderStatusEnum.COMPLETED],
            OrderStatusEnum.ON_HOLD: [OrderStatusEnum.PENDING, OrderStatusEnum.CANCELLED],
            OrderStatusEnum.COMPLETED: [],  # Terminal state
            OrderStatusEnum.CANCELLED: []   # Terminal state
        }
        
        return new_status in valid_transitions.get(self.status, [])


class OrderItem(BaseModel):
    """
    Individual items within an order
    """
    __tablename__ = 'order_items'
    
    # Order reference
    order_id = Column(
        UUID(as_uuid=True),
        ForeignKey('orders.id'),
        nullable=False,
        doc="Reference to the parent order"
    )
    
    # Product reference
    product_id = Column(
        UUID(as_uuid=True),
        ForeignKey('products.id'),
        nullable=False,
        doc="Reference to the product"
    )
    
    # Item details
    quantity = Column(
        Integer,
        nullable=False,
        doc="Quantity of the product ordered"
    )
    
    unit_price = Column(
        Numeric(15, 2),
        nullable=False,
        doc="Unit price of the product"
    )
    
    subtotal = Column(
        Numeric(15, 2),
        nullable=False,
        doc="Subtotal for this line item (quantity * unit_price)"
    )
    
    # Additional item information
    specifications = Column(
        Text,
        doc="Special specifications or requirements for this item"
    )
    
    # Relationships
    order = relationship("Order", back_populates="order_items")
    product = relationship("Product", back_populates="order_items")
    
    # Indexes
    __table_args__ = (
        Index('idx_order_item_order', 'order_id'),
        Index('idx_order_item_product', 'product_id'),
    )
    
    @validates('quantity')
    def validate_quantity(self, key, quantity):
        """Validate quantity is positive"""
        if quantity is not None and quantity <= 0:
            raise ValueError("Quantity must be positive")
        return quantity
    
    @validates('unit_price')
    def validate_unit_price(self, key, price):
        """Validate unit price is non-negative"""
        if price is not None and price < 0:
            raise ValueError("Unit price cannot be negative")
        return price
    
    def calculate_subtotal(self):
        """Calculate and update subtotal"""
        if self.quantity and self.unit_price:
            self.subtotal = Decimal(str(self.quantity)) * self.unit_price
        return self.subtotal


class OrderStatus(BaseModel):
    """
    Order status history tracking
    """
    __tablename__ = 'order_statuses'
    
    # Order reference
    order_id = Column(
        UUID(as_uuid=True),
        ForeignKey('orders.id'),
        nullable=False,
        doc="Reference to the order"
    )
    
    # Status information
    status = Column(
        SQLEnum(OrderStatusEnum),
        nullable=False,
        doc="Order status at this point in time"
    )
    
    previous_status = Column(
        SQLEnum(OrderStatusEnum),
        doc="Previous order status"
    )
    
    # Status change details
    reason = Column(
        Text,
        doc="Reason for status change"
    )
    
    notes = Column(
        Text,
        doc="Additional notes about the status change"
    )
    
    # Relationships
    order = relationship("Order", back_populates="order_statuses")
    
    # Indexes
    __table_args__ = (
        Index('idx_order_status_order', 'order_id'),
        Index('idx_order_status_status', 'status'),
        Index('idx_order_status_created', 'created_at'),
    )


class OrderDocument(BaseModel):
    """
    Documents associated with orders
    """
    __tablename__ = 'order_documents'
    
    # Order reference
    order_id = Column(
        UUID(as_uuid=True),
        ForeignKey('orders.id'),
        nullable=False,
        doc="Reference to the order"
    )
    
    # Document reference
    document_id = Column(
        UUID(as_uuid=True),
        ForeignKey('documents.id'),
        nullable=False,
        doc="Reference to the document"
    )
    
    # Association details
    document_purpose = Column(
        String(100),
        doc="Purpose of this document for the order (e.g., 'invoice', 'shipping_label')"
    )
    
    is_required = Column(
        String(10),
        default='false',
        doc="Whether this document is required for order completion"
    )
    
    # Relationships
    order = relationship("Order", back_populates="order_documents")
    document = relationship("Document", back_populates="order_documents")
    
    # Indexes
    __table_args__ = (
        Index('idx_order_document_order', 'order_id'),
        Index('idx_order_document_document', 'document_id'),
    )