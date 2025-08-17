"""
User management models for authentication and authorization.
"""

import uuid
from datetime import datetime, timedelta
from typing import Optional, List
from sqlalchemy import Column, String, Boolean, DateTime, Text, ForeignKey, Table, Enum as SQLEnum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship, Session
from enum import Enum
from backend.models.base import BaseModel, MetadataMixin


class UserRole(str, Enum):
    """Enumeration of user roles"""
    ADMIN = "admin"
    MANAGER = "manager"
    USER = "user"
    VIEWER = "viewer"


class UserStatus(str, Enum):
    """Enumeration of user status"""
    ACTIVE = "active"
    INACTIVE = "inactive"
    SUSPENDED = "suspended"
    PENDING = "pending"


# Association table for many-to-many relationship between users and permissions
user_permissions = Table(
    'user_permissions',
    BaseModel.metadata,
    Column('user_id', UUID(as_uuid=True), ForeignKey('users.id'), primary_key=True),
    Column('permission_id', UUID(as_uuid=True), ForeignKey('permissions.id'), primary_key=True)
)


class Permission(BaseModel):
    """Permission model for fine-grained access control"""
    
    __tablename__ = 'permissions'
    
    name = Column(
        String(100),
        unique=True,
        nullable=False,
        doc="Unique permission name (e.g., 'orders.create', 'vendors.read')"
    )
    
    description = Column(
        String(255),
        nullable=True,
        doc="Human-readable description of the permission"
    )
    
    resource = Column(
        String(50),
        nullable=False,
        doc="Resource this permission applies to (e.g., 'orders', 'vendors')"
    )
    
    action = Column(
        String(50),
        nullable=False,
        doc="Action this permission allows (e.g., 'create', 'read', 'update', 'delete')"
    )
    
    # Relationships
    users = relationship(
        "User",
        secondary=user_permissions,
        back_populates="permissions"
    )
    
    def __repr__(self) -> str:
        return f"<Permission(name={self.name}, resource={self.resource}, action={self.action})>"


class User(BaseModel, MetadataMixin):
    """User model for authentication and authorization"""
    
    __tablename__ = 'users'
    
    # Basic user information
    username = Column(
        String(50),
        unique=True,
        nullable=False,
        index=True,
        doc="Unique username for login"
    )
    
    email = Column(
        String(255),
        unique=True,
        nullable=False,
        index=True,
        doc="User's email address"
    )
    
    password_hash = Column(
        String(255),
        nullable=False,
        doc="Hashed password"
    )
    
    # Personal information
    first_name = Column(
        String(100),
        nullable=False,
        doc="User's first name"
    )
    
    last_name = Column(
        String(100),
        nullable=False,
        doc="User's last name"
    )
    
    phone = Column(
        String(20),
        nullable=True,
        doc="User's phone number"
    )
    
    # Role and status
    role = Column(
        SQLEnum(UserRole),
        nullable=False,
        default=UserRole.USER,
        doc="User's primary role"
    )
    
    status = Column(
        SQLEnum(UserStatus),
        nullable=False,
        default=UserStatus.PENDING,
        doc="User's account status"
    )
    
    # Authentication and security
    email_verified = Column(
        Boolean,
        default=False,
        nullable=False,
        doc="Whether the user's email has been verified"
    )
    
    email_verification_token = Column(
        String(255),
        nullable=True,
        doc="Token for email verification"
    )
    
    password_reset_token = Column(
        String(255),
        nullable=True,
        doc="Token for password reset"
    )
    
    password_reset_expires = Column(
        DateTime,
        nullable=True,
        doc="Expiration time for password reset token"
    )
    
    last_login = Column(
        DateTime,
        nullable=True,
        doc="Timestamp of last successful login"
    )
    
    failed_login_attempts = Column(
        String(10),
        default="0",
        nullable=False,
        doc="Number of consecutive failed login attempts"
    )
    
    locked_until = Column(
        DateTime,
        nullable=True,
        doc="Account locked until this timestamp"
    )
    
    # Preferences
    timezone = Column(
        String(50),
        default="UTC",
        nullable=False,
        doc="User's preferred timezone"
    )
    
    language = Column(
        String(10),
        default="en",
        nullable=False,
        doc="User's preferred language"
    )
    
    # Relationships
    permissions = relationship(
        "Permission",
        secondary=user_permissions,
        back_populates="users"
    )
    
    def __repr__(self) -> str:
        return f"<User(username={self.username}, email={self.email}, role={self.role})>"
    
    @property
    def full_name(self) -> str:
        """Get user's full name"""
        return f"{self.first_name} {self.last_name}".strip()
    
    @property
    def is_admin(self) -> bool:
        """Check if user has admin role"""
        return self.role == UserRole.ADMIN
    
    @property
    def is_manager(self) -> bool:
        """Check if user has manager role or higher"""
        return self.role in [UserRole.ADMIN, UserRole.MANAGER]
    
    @property
    def is_active_user(self) -> bool:
        """Check if user is active and not locked"""
        return (
            self.status == UserStatus.ACTIVE and
            self.is_active and
            (self.locked_until is None or self.locked_until < datetime.utcnow())
        )
    
    @property
    def is_locked(self) -> bool:
        """Check if user account is locked"""
        return self.locked_until is not None and self.locked_until > datetime.utcnow()
    
    def has_permission(self, permission_name: str) -> bool:
        """
        Check if user has a specific permission.
        
        Args:
            permission_name: Name of the permission to check
            
        Returns:
            True if user has the permission, False otherwise
        """
        # Admins have all permissions
        if self.is_admin:
            return True
        
        # Check explicit permissions
        return any(perm.name == permission_name for perm in self.permissions)
    
    def has_resource_access(self, resource: str, action: str) -> bool:
        """
        Check if user has access to perform an action on a resource.
        
        Args:
            resource: Resource name (e.g., 'orders', 'vendors')
            action: Action name (e.g., 'create', 'read', 'update', 'delete')
            
        Returns:
            True if user has access, False otherwise
        """
        # Admins have all access
        if self.is_admin:
            return True
        
        # Check for specific permission
        permission_name = f"{resource}.{action}"
        if self.has_permission(permission_name):
            return True
        
        # Check for wildcard permissions
        wildcard_permission = f"{resource}.*"
        return self.has_permission(wildcard_permission)
    
    def add_permission(self, permission: Permission) -> None:
        """
        Add a permission to the user.
        
        Args:
            permission: Permission object to add
        """
        if permission not in self.permissions:
            self.permissions.append(permission)
    
    def remove_permission(self, permission: Permission) -> None:
        """
        Remove a permission from the user.
        
        Args:
            permission: Permission object to remove
        """
        if permission in self.permissions:
            self.permissions.remove(permission)
    
    def set_password_reset_token(self, token: str, expires_in_hours: int = 24) -> None:
        """
        Set password reset token with expiration.
        
        Args:
            token: Reset token
            expires_in_hours: Hours until token expires
        """
        self.password_reset_token = token
        self.password_reset_expires = datetime.utcnow() + timedelta(hours=expires_in_hours)
    
    def clear_password_reset_token(self) -> None:
        """Clear password reset token and expiration"""
        self.password_reset_token = None
        self.password_reset_expires = None
    
    def is_password_reset_token_valid(self, token: str) -> bool:
        """
        Check if password reset token is valid.
        
        Args:
            token: Token to validate
            
        Returns:
            True if token is valid and not expired, False otherwise
        """
        return (
            self.password_reset_token == token and
            self.password_reset_expires is not None and
            self.password_reset_expires > datetime.utcnow()
        )
    
    def record_login_attempt(self, success: bool, ip_address: str = None) -> None:
        """
        Record a login attempt.
        
        Args:
            success: Whether the login was successful
            ip_address: IP address of the login attempt
        """
        if success:
            self.last_login = datetime.utcnow()
            self.failed_login_attempts = "0"
            self.locked_until = None
        else:
            # Increment failed attempts
            current_attempts = int(self.failed_login_attempts or "0")
            self.failed_login_attempts = str(current_attempts + 1)
            
            # Lock account after 5 failed attempts
            if current_attempts + 1 >= 5:
                self.locked_until = datetime.utcnow() + timedelta(minutes=30)
    
    def unlock_account(self) -> None:
        """Unlock the user account"""
        self.locked_until = None
        self.failed_login_attempts = "0"
    
    def activate(self) -> None:
        """Activate the user account"""
        self.status = UserStatus.ACTIVE
        self.email_verified = True
        self.email_verification_token = None
    
    def deactivate(self) -> None:
        """Deactivate the user account"""
        self.status = UserStatus.INACTIVE
    
    def suspend(self) -> None:
        """Suspend the user account"""
        self.status = UserStatus.SUSPENDED
    
    @classmethod
    def get_by_username(cls, session: Session, username: str) -> Optional['User']:
        """
        Get user by username.
        
        Args:
            session: Database session
            username: Username to search for
            
        Returns:
            User object or None
        """
        return session.query(cls).filter(
            cls.username == username,
            cls.is_active == True
        ).first()
    
    @classmethod
    def get_by_email(cls, session: Session, email: str) -> Optional['User']:
        """
        Get user by email.
        
        Args:
            session: Database session
            email: Email to search for
            
        Returns:
            User object or None
        """
        return session.query(cls).filter(
            cls.email == email,
            cls.is_active == True
        ).first()
    
    @classmethod
    def get_active_users(cls, session: Session) -> List['User']:
        """
        Get all active users.
        
        Args:
            session: Database session
            
        Returns:
            List of active users
        """
        return session.query(cls).filter(
            cls.status == UserStatus.ACTIVE,
            cls.is_active == True
        ).all()
    
    def to_dict(self, exclude_fields: Optional[List[str]] = None) -> dict:
        """
        Convert user to dictionary, excluding sensitive fields by default.
        
        Args:
            exclude_fields: Additional fields to exclude
            
        Returns:
            Dictionary representation of user
        """
        default_exclude = [
            'password_hash',
            'password_reset_token',
            'email_verification_token'
        ]
        
        if exclude_fields:
            default_exclude.extend(exclude_fields)
        
        result = super().to_dict(exclude_fields=default_exclude)
        
        # Add computed properties
        result['full_name'] = self.full_name
        result['is_admin'] = self.is_admin
        result['is_manager'] = self.is_manager
        result['is_active_user'] = self.is_active_user
        result['is_locked'] = self.is_locked
        
        return result


class UserSession(BaseModel):
    """Model for tracking user sessions"""
    
    __tablename__ = 'user_sessions'
    
    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey('users.id'),
        nullable=False,
        doc="ID of the user this session belongs to"
    )
    
    session_token = Column(
        String(255),
        unique=True,
        nullable=False,
        doc="Unique session token"
    )
    
    ip_address = Column(
        String(45),  # IPv6 addresses can be up to 45 characters
        nullable=True,
        doc="IP address of the session"
    )
    
    user_agent = Column(
        Text,
        nullable=True,
        doc="User agent string from the browser"
    )
    
    expires_at = Column(
        DateTime,
        nullable=False,
        doc="When this session expires"
    )
    
    last_activity = Column(
        DateTime,
        default=datetime.utcnow,
        nullable=False,
        doc="Last activity timestamp"
    )
    
    is_revoked = Column(
        Boolean,
        default=False,
        nullable=False,
        doc="Whether this session has been revoked"
    )
    
    # Relationships
    user = relationship("User", backref="sessions")
    
    def __repr__(self) -> str:
        return f"<UserSession(user_id={self.user_id}, ip_address={self.ip_address})>"
    
    @property
    def is_expired(self) -> bool:
        """Check if session is expired"""
        return datetime.utcnow() > self.expires_at
    
    @property
    def is_valid(self) -> bool:
        """Check if session is valid (not expired and not revoked)"""
        return not self.is_expired and not self.is_revoked and self.is_active
    
    def revoke(self) -> None:
        """Revoke this session"""
        self.is_revoked = True
    
    def extend_session(self, hours: int = 24) -> None:
        """
        Extend session expiration.
        
        Args:
            hours: Number of hours to extend the session
        """
        self.expires_at = datetime.utcnow() + timedelta(hours=hours)
        self.last_activity = datetime.utcnow()
    
    @classmethod
    def cleanup_expired_sessions(cls, session: Session) -> int:
        """
        Clean up expired sessions.
        
        Args:
            session: Database session
            
        Returns:
            Number of sessions cleaned up
        """
        expired_sessions = session.query(cls).filter(
            cls.expires_at < datetime.utcnow()
        ).all()
        
        count = len(expired_sessions)
        
        for expired_session in expired_sessions:
            session.delete(expired_session)
        
        return count