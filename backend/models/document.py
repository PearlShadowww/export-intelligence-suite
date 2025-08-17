"""
Document-related models for the Export Software Suite
"""
import uuid
from enum import Enum
from typing import Optional
from sqlalchemy import (
    Column, String, Text, Integer, DateTime, Boolean,
    ForeignKey, Enum as SQLEnum, Index
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship, validates
from backend.models.base import BaseModel, MetadataMixin


class DocumentTypeEnum(str, Enum):
    """Document type enumeration"""
    INVOICE = "invoice"
    PACKING_LIST = "packing_list"
    BILL_OF_LADING = "bill_of_lading"
    CERTIFICATE_OF_ORIGIN = "certificate_of_origin"
    EXPORT_LICENSE = "export_license"
    COMMERCIAL_INVOICE = "commercial_invoice"
    SHIPPING_LABEL = "shipping_label"
    CUSTOMS_DECLARATION = "customs_declaration"
    INSURANCE_CERTIFICATE = "insurance_certificate"
    QUALITY_CERTIFICATE = "quality_certificate"
    CONTRACT = "contract"
    PURCHASE_ORDER = "purchase_order"
    CORRESPONDENCE = "correspondence"
    OTHER = "other"


class DocumentStatusEnum(str, Enum):
    """Document status enumeration"""
    DRAFT = "draft"
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXPIRED = "expired"
    ARCHIVED = "archived"


class AccessLevelEnum(str, Enum):
    """Document access level enumeration"""
    PUBLIC = "public"
    INTERNAL = "internal"
    CONFIDENTIAL = "confidential"
    RESTRICTED = "restricted"


class Document(BaseModel, MetadataMixin):
    """
    Document management entity for storing file metadata and references
    """
    __tablename__ = 'documents'
    
    # Basic document information
    title = Column(
        String(200),
        nullable=False,
        doc="Document title"
    )
    
    description = Column(
        Text,
        doc="Document description"
    )
    
    document_number = Column(
        String(100),
        doc="Document reference number"
    )
    
    # Document type and classification
    document_type_id = Column(
        UUID(as_uuid=True),
        ForeignKey('document_types.id'),
        nullable=False,
        doc="Reference to document type"
    )
    
    status = Column(
        SQLEnum(DocumentStatusEnum),
        default=DocumentStatusEnum.DRAFT,
        nullable=False,
        doc="Current document status"
    )
    
    # File information
    file_name = Column(
        String(255),
        nullable=False,
        doc="Original file name"
    )
    
    file_path = Column(
        String(500),
        nullable=False,
        doc="File storage path"
    )
    
    file_size = Column(
        Integer,
        doc="File size in bytes"
    )
    
    mime_type = Column(
        String(100),
        doc="MIME type of the file"
    )
    
    file_hash = Column(
        String(64),
        doc="SHA-256 hash of the file for integrity checking"
    )
    
    # Version control
    version = Column(
        String(20),
        default="1.0",
        doc="Document version"
    )
    
    is_latest_version = Column(
        Boolean,
        default=True,
        doc="Whether this is the latest version"
    )
    
    previous_version_id = Column(
        UUID(as_uuid=True),
        ForeignKey('documents.id'),
        doc="Reference to previous version"
    )
    
    # Access control
    access_level = Column(
        SQLEnum(AccessLevelEnum),
        default=AccessLevelEnum.INTERNAL,
        nullable=False,
        doc="Document access level"
    )
    
    # Dates
    document_date = Column(
        DateTime,
        doc="Date on the document (not creation date)"
    )
    
    expiry_date = Column(
        DateTime,
        doc="Document expiry date"
    )
    
    # Approval workflow
    approved_by = Column(
        UUID(as_uuid=True),
        doc="ID of user who approved the document"
    )
    
    approved_at = Column(
        DateTime,
        doc="Timestamp when document was approved"
    )
    
    rejection_reason = Column(
        Text,
        doc="Reason for rejection if status is rejected"
    )
    
    # Relationships
    document_type = relationship("DocumentType", back_populates="documents")
    previous_version = relationship("Document", remote_side="Document.id")
    order_documents = relationship("OrderDocument", back_populates="document")
    
    # Indexes
    __table_args__ = (
        Index('idx_document_title', 'title'),
        Index('idx_document_number', 'document_number'),
        Index('idx_document_type', 'document_type_id'),
        Index('idx_document_status', 'status'),
        Index('idx_document_file_hash', 'file_hash'),
        Index('idx_document_expiry', 'expiry_date'),
        Index('idx_document_latest', 'is_latest_version'),
    )
    
    @validates('file_size')
    def validate_file_size(self, key, size):
        """Validate file size is non-negative"""
        if size is not None and size < 0:
            raise ValueError("File size cannot be negative")
        return size
    
    @property
    def is_expired(self) -> bool:
        """Check if document is expired"""
        if self.expiry_date:
            from datetime import datetime
            return datetime.utcnow() > self.expiry_date
        return False
    
    def approve(self, user_id: uuid.UUID, approval_date: Optional[DateTime] = None):
        """Approve the document"""
        from datetime import datetime
        self.status = DocumentStatusEnum.APPROVED
        self.approved_by = user_id
        self.approved_at = approval_date or datetime.utcnow()
    
    def reject(self, reason: str):
        """Reject the document"""
        self.status = DocumentStatusEnum.REJECTED
        self.rejection_reason = reason
        self.approved_by = None
        self.approved_at = None


class DocumentType(BaseModel):
    """
    Document type configuration and validation rules
    """
    __tablename__ = 'document_types'
    
    # Type information
    name = Column(
        String(100),
        unique=True,
        nullable=False,
        doc="Document type name"
    )
    
    code = Column(
        String(20),
        unique=True,
        nullable=False,
        doc="Document type code"
    )
    
    description = Column(
        Text,
        doc="Document type description"
    )
    
    # Validation rules
    allowed_file_types = Column(
        String(200),
        doc="Comma-separated list of allowed file extensions"
    )
    
    max_file_size = Column(
        Integer,
        doc="Maximum file size in bytes"
    )
    
    requires_approval = Column(
        Boolean,
        default=False,
        doc="Whether documents of this type require approval"
    )
    
    has_expiry = Column(
        Boolean,
        default=False,
        doc="Whether documents of this type have expiry dates"
    )
    
    # Template information
    template_path = Column(
        String(500),
        doc="Path to document template file"
    )
    
    # Categorization
    category = Column(
        String(50),
        doc="Document category for grouping"
    )
    
    sort_order = Column(
        Integer,
        default=0,
        doc="Sort order for display"
    )
    
    # Relationships
    documents = relationship("Document", back_populates="document_type")
    
    # Indexes
    __table_args__ = (
        Index('idx_document_type_name', 'name'),
        Index('idx_document_type_code', 'code'),
        Index('idx_document_type_category', 'category'),
    )
    
    def is_file_type_allowed(self, file_extension: str) -> bool:
        """Check if file type is allowed for this document type"""
        if not self.allowed_file_types:
            return True  # No restrictions
        
        allowed_types = [ext.strip().lower() for ext in self.allowed_file_types.split(',')]
        return file_extension.lower() in allowed_types
    
    def is_file_size_valid(self, file_size: int) -> bool:
        """Check if file size is within limits"""
        if not self.max_file_size:
            return True  # No size limit
        
        return file_size <= self.max_file_size