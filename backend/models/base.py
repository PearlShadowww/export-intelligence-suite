"""
Base model classes and mixins for the Export Software Suite
"""
import uuid
from datetime import datetime
from typing import Optional, Any, Dict
from sqlalchemy import Column, String, DateTime, Boolean, Text, event
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.ext.declarative import declared_attr
from sqlalchemy.orm import Session
from config.database import Base


class TimestampMixin:
    """Mixin for adding timestamp fields to models"""
    
    created_at = Column(
        DateTime, 
        default=datetime.utcnow, 
        nullable=False,
        doc="Timestamp when the record was created"
    )
    
    updated_at = Column(
        DateTime, 
        default=datetime.utcnow, 
        onupdate=datetime.utcnow, 
        nullable=False,
        doc="Timestamp when the record was last updated"
    )


class AuditMixin:
    """Mixin for adding audit fields to models"""
    
    @declared_attr
    def created_by(cls):
        return Column(
            UUID(as_uuid=True),
            nullable=True,  # Allow null for system-created records
            doc="ID of the user who created this record"
        )
    
    @declared_attr
    def updated_by(cls):
        return Column(
            UUID(as_uuid=True),
            nullable=True,
            doc="ID of the user who last updated this record"
        )


class SoftDeleteMixin:
    """Mixin for soft delete functionality"""
    
    is_active = Column(
        Boolean, 
        default=True, 
        nullable=False,
        doc="Whether this record is active (not soft-deleted)"
    )
    
    deleted_at = Column(
        DateTime,
        nullable=True,
        doc="Timestamp when the record was soft-deleted"
    )
    
    @declared_attr
    def deleted_by(cls):
        return Column(
            UUID(as_uuid=True),
            nullable=True,
            doc="ID of the user who soft-deleted this record"
        )
    
    def soft_delete(self, user_id: Optional[uuid.UUID] = None):
        """Soft delete this record"""
        self.is_active = False
        self.deleted_at = datetime.utcnow()
        self.deleted_by = user_id
    
    def restore(self):
        """Restore a soft-deleted record"""
        self.is_active = True
        self.deleted_at = None
        self.deleted_by = None


class BaseModel(Base, TimestampMixin, AuditMixin, SoftDeleteMixin):
    """
    Base model class with common fields and functionality
    
    All models should inherit from this class to get:
    - UUID primary key
    - Timestamp fields (created_at, updated_at)
    - Audit fields (created_by, updated_by)
    - Soft delete functionality (is_active, deleted_at, deleted_by)
    """
    
    __abstract__ = True
    
    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        nullable=False,
        doc="Unique identifier for this record"
    )
    
    def __repr__(self) -> str:
        """String representation of the model"""
        return f"<{self.__class__.__name__}(id={self.id})>"
    
    def to_dict(self, exclude_fields: Optional[list] = None) -> Dict[str, Any]:
        """
        Convert model instance to dictionary
        
        Args:
            exclude_fields: List of field names to exclude from the dictionary
            
        Returns:
            Dictionary representation of the model
        """
        exclude_fields = exclude_fields or []
        result = {}
        
        for column in self.__table__.columns:
            if column.name not in exclude_fields:
                value = getattr(self, column.name)
                # Convert datetime objects to ISO format strings
                if isinstance(value, datetime):
                    value = value.isoformat()
                # Convert UUID objects to strings
                elif isinstance(value, uuid.UUID):
                    value = str(value)
                result[column.name] = value
        
        return result
    
    def update_from_dict(self, data: Dict[str, Any], exclude_fields: Optional[list] = None):
        """
        Update model instance from dictionary
        
        Args:
            data: Dictionary with field names and values
            exclude_fields: List of field names to exclude from update
        """
        exclude_fields = exclude_fields or ['id', 'created_at', 'created_by']
        
        for key, value in data.items():
            if key not in exclude_fields and hasattr(self, key):
                setattr(self, key, value)
    
    @classmethod
    def get_active_query(cls, session: Session):
        """Get query for active (non-soft-deleted) records"""
        return session.query(cls).filter(cls.is_active == True)
    
    @classmethod
    def get_by_id(cls, session: Session, record_id: uuid.UUID, include_inactive: bool = False):
        """
        Get record by ID
        
        Args:
            session: Database session
            record_id: UUID of the record
            include_inactive: Whether to include soft-deleted records
            
        Returns:
            Model instance or None
        """
        query = session.query(cls).filter(cls.id == record_id)
        
        if not include_inactive:
            query = query.filter(cls.is_active == True)
        
        return query.first()
    
    def save(self, session: Session, user_id: Optional[uuid.UUID] = None):
        """
        Save the model instance to database
        
        Args:
            session: Database session
            user_id: ID of the user performing the operation
        """
        # Set audit fields
        if user_id:
            if not self.created_by:
                self.created_by = user_id
            self.updated_by = user_id
        
        session.add(self)
        session.flush()  # Flush to get the ID without committing
        return self
    
    def delete(self, session: Session, user_id: Optional[uuid.UUID] = None, hard_delete: bool = False):
        """
        Delete the model instance
        
        Args:
            session: Database session
            user_id: ID of the user performing the operation
            hard_delete: Whether to perform hard delete instead of soft delete
        """
        if hard_delete:
            session.delete(self)
        else:
            self.soft_delete(user_id)
            session.add(self)
        
        session.flush()


class MetadataMixin:
    """Mixin for adding metadata fields to models"""
    
    metadata_json = Column(
        Text,
        nullable=True,
        doc="JSON metadata for additional flexible data storage"
    )
    
    notes = Column(
        Text,
        nullable=True,
        doc="Free-text notes or comments"
    )
    
    tags = Column(
        String(500),
        nullable=True,
        doc="Comma-separated tags for categorization"
    )


# Event listeners for automatic audit field updates
@event.listens_for(BaseModel, 'before_update', propagate=True)
def receive_before_update(mapper, connection, target):
    """Update the updated_at timestamp before update"""
    target.updated_at = datetime.utcnow()


@event.listens_for(BaseModel, 'before_insert', propagate=True)
def receive_before_insert(mapper, connection, target):
    """Set timestamps before insert"""
    now = datetime.utcnow()
    target.created_at = now
    target.updated_at = now


# Custom query class for additional functionality
class ActiveRecordQuery:
    """Custom query methods for active record pattern"""
    
    @classmethod
    def active_only(cls, query):
        """Filter query to only active records"""
        return query.filter(cls.is_active == True)
    
    @classmethod
    def created_between(cls, query, start_date: datetime, end_date: datetime):
        """Filter query by creation date range"""
        return query.filter(cls.created_at.between(start_date, end_date))
    
    @classmethod
    def updated_since(cls, query, since_date: datetime):
        """Filter query by records updated since a date"""
        return query.filter(cls.updated_at >= since_date)
    
    @classmethod
    def created_by_user(cls, query, user_id: uuid.UUID):
        """Filter query by creator user ID"""
        return query.filter(cls.created_by == user_id)