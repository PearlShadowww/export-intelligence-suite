"""
Models package for the Export Software Suite

This package contains all database models and related functionality.
"""

from .base import (
    BaseModel,
    TimestampMixin,
    AuditMixin,
    SoftDeleteMixin,
    MetadataMixin,
    ActiveRecordQuery
)

from .order import (
    Order,
    OrderItem,
    OrderStatus,
    OrderDocument,
    OrderStatusEnum,
    OrderPriorityEnum
)

from .vendor import (
    Vendor,
    VendorContact,
    VendorProduct,
    VendorStatusEnum,
    VendorTypeEnum,
    ContactTypeEnum
)

from .client import (
    Client,
    ClientContact,
    ClientHistory,
    ClientStatusEnum,
    ClientTypeEnum,
    InteractionTypeEnum,
    PaymentTermsEnum
)

from .product import (
    Product,
    ProductCategory,
    HSCode,
    ProductStatusEnum,
    UnitOfMeasureEnum
)

from .document import (
    Document,
    DocumentType,
    DocumentTypeEnum,
    DocumentStatusEnum,
    AccessLevelEnum
)

from .user import (
    User,
    Permission,
    UserSession,
    UserRole,
    UserStatus,
    user_permissions
)

__all__ = [
    # Base classes
    'BaseModel',
    'TimestampMixin', 
    'AuditMixin',
    'SoftDeleteMixin',
    'MetadataMixin',
    'ActiveRecordQuery',
    
    # Order models
    'Order',
    'OrderItem',
    'OrderStatus',
    'OrderDocument',
    'OrderStatusEnum',
    'OrderPriorityEnum',
    
    # Vendor models
    'Vendor',
    'VendorContact',
    'VendorProduct',
    'VendorStatusEnum',
    'VendorTypeEnum',
    'ContactTypeEnum',
    
    # Client models
    'Client',
    'ClientContact',
    'ClientHistory',
    'ClientStatusEnum',
    'ClientTypeEnum',
    'InteractionTypeEnum',
    'PaymentTermsEnum',
    
    # Product models
    'Product',
    'ProductCategory',
    'HSCode',
    'ProductStatusEnum',
    'UnitOfMeasureEnum',
    
    # Document models
    'Document',
    'DocumentType',
    'DocumentTypeEnum',
    'DocumentStatusEnum',
    'AccessLevelEnum',
    
    # User models
    'User',
    'Permission',
    'UserSession',
    'UserRole',
    'UserStatus',
    'user_permissions'
]