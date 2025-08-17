"""
Tests for user management models.
"""

import pytest
import uuid
from datetime import datetime, timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from backend.models.base import BaseModel
from backend.models.user import User, Permission, UserSession, UserRole, UserStatus
from backend.utils.auth_utils import AuthUtils


# Test database setup
@pytest.fixture(scope="function")
def db_session():
    """Create a test database session"""
    engine = create_engine("sqlite:///:memory:")
    BaseModel.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)
    session = SessionLocal()
    yield session
    session.close()


@pytest.fixture
def sample_user(db_session):
    """Create a sample user for testing"""
    user = User(
        username="testuser",
        email="test@example.com",
        password_hash=AuthUtils.hash_password("testpassword123"),
        first_name="Test",
        last_name="User",
        role=UserRole.USER,
        status=UserStatus.ACTIVE
    )
    user.save(db_session)
    db_session.commit()
    return user


@pytest.fixture
def sample_permission(db_session):
    """Create a sample permission for testing"""
    permission = Permission(
        name="orders.create",
        description="Create new orders",
        resource="orders",
        action="create"
    )
    permission.save(db_session)
    db_session.commit()
    return permission


class TestUser:
    """Test cases for User model"""
    
    def test_user_creation(self, db_session):
        """Test user creation with required fields"""
        user = User(
            username="newuser",
            email="newuser@example.com",
            password_hash=AuthUtils.hash_password("password123"),
            first_name="New",
            last_name="User"
        )
        
        user.save(db_session)
        db_session.commit()
        
        assert user.id is not None
        assert user.username == "newuser"
        assert user.email == "newuser@example.com"
        assert user.first_name == "New"
        assert user.last_name == "User"
        assert user.role == UserRole.USER  # Default role
        assert user.status == UserStatus.PENDING  # Default status
        assert user.is_active is True
        assert user.created_at is not None
    
    def test_user_full_name_property(self, sample_user):
        """Test full_name property"""
        assert sample_user.full_name == "Test User"
    
    def test_user_is_admin_property(self, db_session):
        """Test is_admin property"""
        admin_user = User(
            username="admin",
            email="admin@example.com",
            password_hash=AuthUtils.hash_password("password123"),
            first_name="Admin",
            last_name="User",
            role=UserRole.ADMIN
        )
        admin_user.save(db_session)
        
        regular_user = User(
            username="regular",
            email="regular@example.com",
            password_hash=AuthUtils.hash_password("password123"),
            first_name="Regular",
            last_name="User",
            role=UserRole.USER
        )
        regular_user.save(db_session)
        
        assert admin_user.is_admin is True
        assert regular_user.is_admin is False
    
    def test_user_is_manager_property(self, db_session):
        """Test is_manager property"""
        admin_user = User(
            username="admin",
            email="admin@example.com",
            password_hash=AuthUtils.hash_password("password123"),
            first_name="Admin",
            last_name="User",
            role=UserRole.ADMIN
        )
        
        manager_user = User(
            username="manager",
            email="manager@example.com",
            password_hash=AuthUtils.hash_password("password123"),
            first_name="Manager",
            last_name="User",
            role=UserRole.MANAGER
        )
        
        regular_user = User(
            username="regular",
            email="regular@example.com",
            password_hash=AuthUtils.hash_password("password123"),
            first_name="Regular",
            last_name="User",
            role=UserRole.USER
        )
        
        assert admin_user.is_manager is True
        assert manager_user.is_manager is True
        assert regular_user.is_manager is False
    
    def test_user_is_active_user_property(self, db_session):
        """Test is_active_user property"""
        active_user = User(
            username="active",
            email="active@example.com",
            password_hash=AuthUtils.hash_password("password123"),
            first_name="Active",
            last_name="User",
            status=UserStatus.ACTIVE
        )
        active_user.save(db_session)  # This sets is_active to True
        
        inactive_user = User(
            username="inactive",
            email="inactive@example.com",
            password_hash=AuthUtils.hash_password("password123"),
            first_name="Inactive",
            last_name="User",
            status=UserStatus.INACTIVE
        )
        inactive_user.save(db_session)  # This sets is_active to True
        
        assert active_user.is_active_user is True
        assert inactive_user.is_active_user is False  # False because status is INACTIVE
    
    def test_user_is_locked_property(self, sample_user):
        """Test is_locked property"""
        # Initially not locked
        assert sample_user.is_locked is False
        
        # Lock the user
        sample_user.locked_until = datetime.utcnow() + timedelta(minutes=30)
        assert sample_user.is_locked is True
        
        # Expired lock
        sample_user.locked_until = datetime.utcnow() - timedelta(minutes=30)
        assert sample_user.is_locked is False
    
    def test_user_has_permission(self, sample_user, sample_permission, db_session):
        """Test has_permission method"""
        # User without permission
        assert sample_user.has_permission("orders.create") is False
        
        # Add permission to user
        sample_user.add_permission(sample_permission)
        db_session.commit()
        
        # User with permission
        assert sample_user.has_permission("orders.create") is True
        
        # Admin user has all permissions
        admin_user = User(
            username="admin",
            email="admin@example.com",
            password_hash=AuthUtils.hash_password("password123"),
            first_name="Admin",
            last_name="User",
            role=UserRole.ADMIN
        )
        assert admin_user.has_permission("any.permission") is True
    
    def test_user_has_resource_access(self, sample_user, sample_permission, db_session):
        """Test has_resource_access method"""
        # User without access
        assert sample_user.has_resource_access("orders", "create") is False
        
        # Add permission to user
        sample_user.add_permission(sample_permission)
        db_session.commit()
        
        # User with access
        assert sample_user.has_resource_access("orders", "create") is True
        
        # Admin user has all access
        admin_user = User(
            username="admin",
            email="admin@example.com",
            password_hash=AuthUtils.hash_password("password123"),
            first_name="Admin",
            last_name="User",
            role=UserRole.ADMIN
        )
        assert admin_user.has_resource_access("any", "action") is True
    
    def test_user_add_remove_permission(self, sample_user, sample_permission, db_session):
        """Test add_permission and remove_permission methods"""
        # Initially no permissions
        assert len(sample_user.permissions) == 0
        
        # Add permission
        sample_user.add_permission(sample_permission)
        db_session.commit()
        assert len(sample_user.permissions) == 1
        assert sample_permission in sample_user.permissions
        
        # Remove permission
        sample_user.remove_permission(sample_permission)
        db_session.commit()
        assert len(sample_user.permissions) == 0
        assert sample_permission not in sample_user.permissions
    
    def test_user_password_reset_token(self, sample_user):
        """Test password reset token functionality"""
        token = "reset_token_123"
        
        # Set reset token
        sample_user.set_password_reset_token(token, expires_in_hours=1)
        assert sample_user.password_reset_token == token
        assert sample_user.password_reset_expires is not None
        
        # Valid token
        assert sample_user.is_password_reset_token_valid(token) is True
        
        # Invalid token
        assert sample_user.is_password_reset_token_valid("wrong_token") is False
        
        # Clear token
        sample_user.clear_password_reset_token()
        assert sample_user.password_reset_token is None
        assert sample_user.password_reset_expires is None
    
    def test_user_record_login_attempt(self, sample_user):
        """Test record_login_attempt method"""
        # Successful login
        sample_user.record_login_attempt(success=True)
        assert sample_user.last_login is not None
        assert sample_user.failed_login_attempts == "0"
        assert sample_user.locked_until is None
        
        # Failed login attempts
        for i in range(5):
            sample_user.record_login_attempt(success=False)
        
        # Should be locked after 5 failed attempts
        assert int(sample_user.failed_login_attempts) >= 5
        assert sample_user.locked_until is not None
    
    def test_user_unlock_account(self, sample_user):
        """Test unlock_account method"""
        # Lock the account
        sample_user.locked_until = datetime.utcnow() + timedelta(minutes=30)
        sample_user.failed_login_attempts = "5"
        
        # Unlock
        sample_user.unlock_account()
        assert sample_user.locked_until is None
        assert sample_user.failed_login_attempts == "0"
    
    def test_user_activate_deactivate_suspend(self, sample_user):
        """Test user status change methods"""
        # Activate
        sample_user.activate()
        assert sample_user.status == UserStatus.ACTIVE
        assert sample_user.email_verified is True
        
        # Deactivate
        sample_user.deactivate()
        assert sample_user.status == UserStatus.INACTIVE
        
        # Suspend
        sample_user.suspend()
        assert sample_user.status == UserStatus.SUSPENDED
    
    def test_user_get_by_username(self, sample_user, db_session):
        """Test get_by_username class method"""
        found_user = User.get_by_username(db_session, "testuser")
        assert found_user is not None
        assert found_user.id == sample_user.id
        
        not_found = User.get_by_username(db_session, "nonexistent")
        assert not_found is None
    
    def test_user_get_by_email(self, sample_user, db_session):
        """Test get_by_email class method"""
        found_user = User.get_by_email(db_session, "test@example.com")
        assert found_user is not None
        assert found_user.id == sample_user.id
        
        not_found = User.get_by_email(db_session, "nonexistent@example.com")
        assert not_found is None
    
    def test_user_get_active_users(self, db_session):
        """Test get_active_users class method"""
        # Create active user
        active_user = User(
            username="active",
            email="active@example.com",
            password_hash=AuthUtils.hash_password("password123"),
            first_name="Active",
            last_name="User",
            status=UserStatus.ACTIVE
        )
        active_user.save(db_session)
        
        # Create inactive user
        inactive_user = User(
            username="inactive",
            email="inactive@example.com",
            password_hash=AuthUtils.hash_password("password123"),
            first_name="Inactive",
            last_name="User",
            status=UserStatus.INACTIVE
        )
        inactive_user.save(db_session)
        
        db_session.commit()
        
        active_users = User.get_active_users(db_session)
        active_usernames = [user.username for user in active_users]
        
        assert "active" in active_usernames
        assert "inactive" not in active_usernames
    
    def test_user_to_dict_excludes_sensitive_fields(self, sample_user):
        """Test to_dict method excludes sensitive fields"""
        user_dict = sample_user.to_dict()
        
        # Should not contain sensitive fields
        assert "password_hash" not in user_dict
        assert "password_reset_token" not in user_dict
        assert "email_verification_token" not in user_dict
        
        # Should contain regular fields
        assert "username" in user_dict
        assert "email" in user_dict
        assert "first_name" in user_dict
        assert "last_name" in user_dict
        
        # Should contain computed properties
        assert "full_name" in user_dict
        assert "is_admin" in user_dict
        assert "is_manager" in user_dict


class TestPermission:
    """Test cases for Permission model"""
    
    def test_permission_creation(self, db_session):
        """Test permission creation"""
        permission = Permission(
            name="test.permission",
            description="Test permission",
            resource="test",
            action="permission"
        )
        
        permission.save(db_session)
        db_session.commit()
        
        assert permission.id is not None
        assert permission.name == "test.permission"
        assert permission.description == "Test permission"
        assert permission.resource == "test"
        assert permission.action == "permission"
    
    def test_permission_repr(self, sample_permission):
        """Test permission string representation"""
        repr_str = repr(sample_permission)
        assert "Permission" in repr_str
        assert "orders.create" in repr_str
        assert "orders" in repr_str
        assert "create" in repr_str


class TestUserSession:
    """Test cases for UserSession model"""
    
    def test_user_session_creation(self, sample_user, db_session):
        """Test user session creation"""
        session_token = "session_token_123"
        expires_at = datetime.utcnow() + timedelta(hours=24)
        
        user_session = UserSession(
            user_id=sample_user.id,
            session_token=session_token,
            ip_address="192.168.1.1",
            user_agent="TestAgent/1.0",
            expires_at=expires_at
        )
        
        user_session.save(db_session)
        db_session.commit()
        
        assert user_session.id is not None
        assert user_session.user_id == sample_user.id
        assert user_session.session_token == session_token
        assert user_session.ip_address == "192.168.1.1"
        assert user_session.user_agent == "TestAgent/1.0"
        assert user_session.expires_at == expires_at
        assert user_session.is_revoked is False
    
    def test_user_session_is_expired(self, sample_user, db_session):
        """Test session expiration check"""
        # Non-expired session
        future_session = UserSession(
            user_id=sample_user.id,
            session_token="future_token",
            expires_at=datetime.utcnow() + timedelta(hours=1)
        )
        assert future_session.is_expired is False
        
        # Expired session
        past_session = UserSession(
            user_id=sample_user.id,
            session_token="past_token",
            expires_at=datetime.utcnow() - timedelta(hours=1)
        )
        assert past_session.is_expired is True
    
    def test_user_session_is_valid(self, sample_user, db_session):
        """Test session validity check"""
        # Valid session
        valid_session = UserSession(
            user_id=sample_user.id,
            session_token="valid_token",
            expires_at=datetime.utcnow() + timedelta(hours=1),
            is_revoked=False
        )
        valid_session.save(db_session)
        assert valid_session.is_valid is True
        
        # Revoked session
        valid_session.revoke()
        assert valid_session.is_valid is False
    
    def test_user_session_revoke(self, sample_user, db_session):
        """Test session revocation"""
        user_session = UserSession(
            user_id=sample_user.id,
            session_token="token_to_revoke",
            expires_at=datetime.utcnow() + timedelta(hours=1)
        )
        user_session.save(db_session)  # This sets is_revoked to False by default
        
        assert user_session.is_revoked is False
        
        user_session.revoke()
        assert user_session.is_revoked is True
    
    def test_user_session_extend(self, sample_user, db_session):
        """Test session extension"""
        original_expires = datetime.utcnow() + timedelta(hours=1)
        
        user_session = UserSession(
            user_id=sample_user.id,
            session_token="token_to_extend",
            expires_at=original_expires
        )
        
        user_session.extend_session(hours=24)
        
        # Should be extended
        assert user_session.expires_at > original_expires
        assert user_session.last_activity is not None
    
    def test_cleanup_expired_sessions(self, sample_user, db_session):
        """Test cleanup of expired sessions"""
        # Create expired session
        expired_session = UserSession(
            user_id=sample_user.id,
            session_token="expired_token",
            expires_at=datetime.utcnow() - timedelta(hours=1)
        )
        expired_session.save(db_session)
        
        # Create valid session
        valid_session = UserSession(
            user_id=sample_user.id,
            session_token="valid_token",
            expires_at=datetime.utcnow() + timedelta(hours=1)
        )
        valid_session.save(db_session)
        
        db_session.commit()
        
        # Cleanup expired sessions
        cleaned_count = UserSession.cleanup_expired_sessions(db_session)
        db_session.commit()
        
        assert cleaned_count == 1
        
        # Check that only valid session remains
        remaining_sessions = db_session.query(UserSession).all()
        assert len(remaining_sessions) == 1
        assert remaining_sessions[0].session_token == "valid_token"