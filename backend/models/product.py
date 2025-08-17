"""
Product-related models for the Export Software Suite
"""
import uuid
from decimal import Decimal
from enum import Enum
from typing import Optional
from sqlalchemy import (
    Column, String, Text, Numeric, Integer, Boolean,
    ForeignKey, Enum as SQLEnum, Index
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship, validates
from backend.models.base import BaseModel, MetadataMixin


class ProductStatusEnum(str, Enum):
    """Product status enumeration"""
    ACTIVE = "active"
    INACTIVE = "inactive"
    DISCONTINUED = "discontinued"
    PENDING_APPROVAL = "pending_approval"


class UnitOfMeasureEnum(str, Enum):
    """Unit of measure enumeration"""
    PIECE = "piece"
    KILOGRAM = "kilogram"
    GRAM = "gram"
    POUND = "pound"
    OUNCE = "ounce"
    LITER = "liter"
    MILLILITER = "milliliter"
    GALLON = "gallon"
    METER = "meter"
    CENTIMETER = "centimeter"
    INCH = "inch"
    FOOT = "foot"
    SQUARE_METER = "square_meter"
    SQUARE_FOOT = "square_foot"
    CUBIC_METER = "cubic_meter"
    CUBIC_FOOT = "cubic_foot"
    BOX = "box"
    CARTON = "carton"
    PALLET = "pallet"


class Product(BaseModel, MetadataMixin):
    """
    Product catalog entity
    """
    __tablename__ = 'products'
    
    # Basic product information
    product_code = Column(
        String(50),
        unique=True,
        nullable=False,
        doc="Unique product identification code"
    )
    
    name = Column(
        String(200),
        nullable=False,
        doc="Product name"
    )
    
    description = Column(
        Text,
        doc="Detailed product description"
    )
    
    short_description = Column(
        String(500),
        doc="Short product description for listings"
    )
    
    status = Column(
        SQLEnum(ProductStatusEnum),
        default=ProductStatusEnum.ACTIVE,
        nullable=False,
        doc="Current product status"
    )
    
    # Category and classification
    category_id = Column(
        UUID(as_uuid=True),
        ForeignKey('product_categories.id'),
        doc="Reference to product category"
    )
    
    hs_code_id = Column(
        UUID(as_uuid=True),
        ForeignKey('hs_codes.id'),
        doc="Reference to Harmonized System code"
    )
    
    # Physical properties
    weight = Column(
        Numeric(10, 3),
        doc="Product weight"
    )
    
    weight_unit = Column(
        SQLEnum(UnitOfMeasureEnum),
        default=UnitOfMeasureEnum.KILOGRAM,
        doc="Unit of measure for weight"
    )
    
    length = Column(
        Numeric(10, 3),
        doc="Product length"
    )
    
    width = Column(
        Numeric(10, 3),
        doc="Product width"
    )
    
    height = Column(
        Numeric(10, 3),
        doc="Product height"
    )
    
    dimension_unit = Column(
        SQLEnum(UnitOfMeasureEnum),
        default=UnitOfMeasureEnum.CENTIMETER,
        doc="Unit of measure for dimensions"
    )
    
    # Packaging information
    unit_of_measure = Column(
        SQLEnum(UnitOfMeasureEnum),
        default=UnitOfMeasureEnum.PIECE,
        nullable=False,
        doc="Primary unit of measure for sales"
    )
    
    units_per_package = Column(
        Integer,
        default=1,
        doc="Number of units per package"
    )
    
    package_type = Column(
        String(50),
        doc="Type of packaging (box, carton, etc.)"
    )
    
    # Pricing information
    base_price = Column(
        Numeric(15, 2),
        doc="Base price for the product"
    )
    
    currency = Column(
        String(3),
        default='USD',
        doc="Currency for the base price"
    )
    
    # Inventory tracking
    track_inventory = Column(
        Boolean,
        default=True,
        doc="Whether to track inventory for this product"
    )
    
    current_stock = Column(
        Integer,
        default=0,
        doc="Current stock quantity"
    )
    
    minimum_stock = Column(
        Integer,
        default=0,
        doc="Minimum stock level for reorder alerts"
    )
    
    # Manufacturing information
    manufacturer = Column(
        String(200),
        doc="Product manufacturer"
    )
    
    brand = Column(
        String(100),
        doc="Product brand"
    )
    
    model_number = Column(
        String(100),
        doc="Manufacturer's model number"
    )
    
    # Compliance and certification
    requires_license = Column(
        Boolean,
        default=False,
        doc="Whether product requires export license"
    )
    
    hazardous_material = Column(
        Boolean,
        default=False,
        doc="Whether product is classified as hazardous material"
    )
    
    # Relationships
    category = relationship("ProductCategory", back_populates="products")
    hs_code = relationship("HSCode", back_populates="products")
    vendor_products = relationship("VendorProduct", back_populates="product")
    order_items = relationship("OrderItem", back_populates="product")
    
    # Indexes
    __table_args__ = (
        Index('idx_product_code', 'product_code'),
        Index('idx_product_name', 'name'),
        Index('idx_product_status', 'status'),
        Index('idx_product_category', 'category_id'),
        Index('idx_product_hs_code', 'hs_code_id'),
        Index('idx_product_manufacturer', 'manufacturer'),
        Index('idx_product_brand', 'brand'),
    )
    
    @validates('base_price')
    def validate_base_price(self, key, price):
        """Validate base price is non-negative"""
        if price is not None and price < 0:
            raise ValueError("Base price cannot be negative")
        return price
    
    @validates('weight', 'length', 'width', 'height')
    def validate_dimensions(self, key, value):
        """Validate physical dimensions are non-negative"""
        if value is not None and value < 0:
            raise ValueError(f"{key} cannot be negative")
        return value
    
    @validates('currency')
    def validate_currency(self, key, currency):
        """Validate currency code format"""
        if currency and len(currency) != 3:
            raise ValueError("Currency code must be 3 characters")
        return currency.upper() if currency else currency
    
    @property
    def volume(self) -> Optional[Decimal]:
        """Calculate product volume if dimensions are available"""
        if all([self.length, self.width, self.height]):
            return self.length * self.width * self.height
        return None
    
    def update_stock(self, quantity_change: int, reason: str = None):
        """Update current stock quantity"""
        if self.track_inventory:
            self.current_stock += quantity_change
            if self.current_stock < 0:
                self.current_stock = 0
    
    def is_low_stock(self) -> bool:
        """Check if product is below minimum stock level"""
        if self.track_inventory and self.minimum_stock:
            return self.current_stock <= self.minimum_stock
        return False


class ProductCategory(BaseModel):
    """
    Hierarchical product categorization
    """
    __tablename__ = 'product_categories'
    
    # Category information
    name = Column(
        String(100),
        nullable=False,
        doc="Category name"
    )
    
    description = Column(
        Text,
        doc="Category description"
    )
    
    code = Column(
        String(20),
        unique=True,
        doc="Category code for identification"
    )
    
    # Hierarchy
    parent_id = Column(
        UUID(as_uuid=True),
        ForeignKey('product_categories.id'),
        doc="Reference to parent category"
    )
    
    level = Column(
        Integer,
        default=0,
        doc="Hierarchy level (0 = root)"
    )
    
    sort_order = Column(
        Integer,
        default=0,
        doc="Sort order within the same level"
    )
    
    # Status
    is_leaf = Column(
        Boolean,
        default=True,
        doc="Whether this is a leaf category (can have products)"
    )
    
    # Relationships
    parent = relationship("ProductCategory", remote_side="ProductCategory.id", back_populates="children")
    children = relationship("ProductCategory", back_populates="parent")
    products = relationship("Product", back_populates="category")
    
    # Indexes
    __table_args__ = (
        Index('idx_category_name', 'name'),
        Index('idx_category_code', 'code'),
        Index('idx_category_parent', 'parent_id'),
        Index('idx_category_level', 'level'),
    )
    
    @property
    def full_path(self) -> str:
        """Get full category path"""
        if self.parent:
            return f"{self.parent.full_path} > {self.name}"
        return self.name


class HSCode(BaseModel):
    """
    Harmonized System codes for international trade classification
    """
    __tablename__ = 'hs_codes'
    
    # HS Code information
    code = Column(
        String(20),
        unique=True,
        nullable=False,
        doc="Harmonized System code"
    )
    
    description = Column(
        Text,
        nullable=False,
        doc="Description of the HS code"
    )
    
    # Hierarchy information
    chapter = Column(
        String(2),
        doc="HS Chapter (first 2 digits)"
    )
    
    heading = Column(
        String(4),
        doc="HS Heading (first 4 digits)"
    )
    
    subheading = Column(
        String(6),
        doc="HS Subheading (first 6 digits)"
    )
    
    # Trade information
    duty_rate = Column(
        Numeric(5, 2),
        doc="Standard duty rate percentage"
    )
    
    # Status
    is_active = Column(
        Boolean,
        default=True,
        doc="Whether this HS code is currently active"
    )
    
    # Relationships
    products = relationship("Product", back_populates="hs_code")
    
    # Indexes
    __table_args__ = (
        Index('idx_hs_code', 'code'),
        Index('idx_hs_chapter', 'chapter'),
        Index('idx_hs_heading', 'heading'),
        Index('idx_hs_subheading', 'subheading'),
    )
    
    @validates('code')
    def validate_code(self, key, code):
        """Validate HS code format"""
        if code and not code.isdigit():
            raise ValueError("HS code must contain only digits")
        return code
    
    @validates('duty_rate')
    def validate_duty_rate(self, key, rate):
        """Validate duty rate is non-negative"""
        if rate is not None and rate < 0:
            raise ValueError("Duty rate cannot be negative")
        return rate