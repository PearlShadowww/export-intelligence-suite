"""
Tests for user management service.
"""

import pytest
import uuid
from datetime import datetime, timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from backend.models.base import BaseModel
from backend.models.user import User, Permission, UserRole, UserStatus
from backend.services.user_service import UserService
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
    user = UserService.create_user(
        db=db_session,
        username="testuser",
        email="test@example.com",
        password="testpassword123",
        first_name="Test",
        last_name="User"
    )
    db_session.commit()
    return user


class TestUserService:
    """Test cases for UserService"""
    
    def test_create_user(self, db_session):
        """Test user creation"""
        user = UserService.create_user(
            db=db_session,
            username="newuser",
            email="newuser@example.com",
            password="password123",
            first_name="New",
            last_name="User",
            role=UserRole.MANAGER,
            phone="123-456-7890"
        )
        
        assert user.id is not None
        assert user.username == "newuser"
        assert user.email == "newuser@example.com"
        assert user.first_name == "New"
        assert user.last_name == "User"
        assert user.role == UserRole.MANAGER
        assert user.phone == "123-456-7890"
        assert user.status == UserStatus.PENDING
        
        # Password should be hashed
        assert user.password_hash != "password123"
        assert AuthUtils.verify_password("password123", user.password_hash)
    
    def test_create_user_duplicate_username(self, db_session, sample_user):
        """Test creating user with duplicate username"""
        with pytest.raises(ValueError, match="Username already exists"):
            UserService.create_user(
                db=db_session,
                username="testuser",  # Same as sample_user
                email="different@example.com",
                password="password123",
                first_name="Different",
                last_name="User"
            )
    
    def test_create_user_duplicate_email(self, db_session, sample_user):
        """Test creating user with duplicate email"""
        with pytest.raises(ValueError, match="Email already exists"):
            UserService.create_user(
                db=db_session,
                username="differentuser",
                email="test@example.com",  # Same as sample_user
                password="password123",
                first_name="Different",
                last_name="User"
            )
    
    def test_get_user_by_id(self, db_session, sample_user):
        """Test getting user by ID"""
        found_user = UserService.get_user_by_id(db_session, sample_user.id)
        assert found_user is not None
        assert found_user.id == sample_user.id
        assert found_user.username == sample_user.username
        
        # Test with non-existent ID
        non_existent_id = uuid.uuid4()
        not_found = UserService.get_user_by_id(db_session, non_existent_id)
        assert not_found is None
    
    def test_get_user_by_username(self, db_session, sample_user):
        """Test getting user by username"""
        found_user = UserService.get_user_by_username(db_session, "testuser")
        assert found_user is not None
        assert found_user.id == sample_user.id
        
        not_found = UserService.get_user_by_username(db_session, "nonexistent")
        assert not_found is None
    
    def test_get_user_by_email(self, db_session, sample_user):
        """Test getting user by email"""
        found_user = UserService.get_user_by_email(db_session, "test@example.com")
        assert found_user is not None
        assert found_user.id == sample_user.id
        
        not_found = UserService.get_user_by_email(db_session, "nonexistent@example.com")
        assert not_found is None
    
    def test_authenticate_user(self, db_session, sample_user):
        """Test user authentication"""
        # Activate user first
        sample_user.activate()
        db_session.commit()
        
        # Successful authentication
        authenticated_user = UserService.authenticate_user(
            db_session, "testuser", "testpassword123"
        )
        assert authenticated_user is not None
        assert authenticated_user.id == sample_user.id
        
        # Wrong password
        failed_auth = UserService.authenticate_user(
            db_session, "testuser", "wrongpassword"
        )
        assert failed_auth is None
        
        # Non-existent user
        failed_auth = UserService.authenticate_user(
            db_session, "nonexistent", "password"
        )
        assert failed_auth is None
        
        # Inactive user
        sample_user.deactivate()
        db_session.commit()
        
        failed_auth = UserService.authenticate_user(
            db_session, "testuser", "testpassword123"
        )
        assert failed_auth is None
    
    def test_update_user(self, db_session, sample_user):
        """Test user update"""
        update_data = {
            "first_name": "Updated",
            "last_name": "Name",
            "phone": "987-654-3210"
        }
        
        updated_user = UserService.update_user(
            db_session, sample_user.id, update_data
        )
        
        assert updated_user.first_name == "Updated"
        assert updated_user.last_name == "Name"
        assert updated_user.phone == "987-654-3210"
        
        # Test with non-existent user
        with pytest.raises(ValueError, match="User not found"):
            UserService.update_user(
                db_session, uuid.uuid4(), update_data
            )
    
    def test_change_user_password(self, db_session, sample_user):
        """Test password change"""
        # Successful password change
        success = UserService.change_user_password(
            db_session, sample_user.id, "testpassword123", "newpassword123"
        )
        assert success is True
        
        # Verify new password works
        assert AuthUtils.verify_password("newpassword123", sample_user.password_hash)
        
        # Wrong current password
        with pytest.raises(ValueError, match="Current password is incorrect"):
            UserService.change_user_password(
                db_session, sample_user.id, "wrongpassword", "anotherpassword"
            )
        
        # Non-existent user
        with pytest.raises(ValueError, match="User not found"):
            UserService.change_user_password(
                db_session, uuid.uuid4(), "password", "newpassword"
            )
    
    def test_reset_user_password(self, db_session, sample_user):
        """Test password reset (admin function)"""
        # Lock the account first
        sample_user.locked_until = datetime.utcnow() + timedelta(hours=1)
        sample_user.failed_login_attempts = "5"
        db_session.commit()
        
        # Reset password
        success = UserService.reset_user_password(
            db_session, sample_user.id, "resetpassword123"
        )
        assert success is True
        
        # Verify new password works
        assert AuthUtils.verify_password("resetpassword123", sample_user.password_hash)
        
        # Verify account is unlocked
        assert sample_user.locked_until is None
        assert sample_user.failed_login_attempts == "0"
        
        # Non-existent user
        with pytest.raises(ValueError, match="User not found"):
            UserService.reset_user_password(
                db_session, uuid.uuid4(), "newpassword"
            )
    
    def test_activate_user(self, db_session, sample_user):
        """Test user activation"""
        activated_user = UserService.activate_user(db_session, sample_user.id)
        
        assert activated_user.status == UserStatus.ACTIVE
        assert activated_user.email_verified is True
        assert activated_user.email_verification_token is None
        
        # Non-existent user
        with pytest.raises(ValueError, match="User not found"):
            UserService.activate_user(db_session, uuid.uuid4())
    
    def test_deactivate_user(self, db_session, sample_user):
        """Test user deactivation"""
        deactivated_user = UserService.deactivate_user(db_session, sample_user.id)
        
        assert deactivated_user.status == UserStatus.INACTIVE
        
        # Non-existent user
        with pytest.raises(ValueError, match="User not found"):
            UserService.deactivate_user(db_session, uuid.uuid4())
    
    def test_suspend_user(self, db_session, sample_user):
        """Test user suspension"""
        suspended_user = UserService.suspend_user(db_session, sample_user.id)
        
        assert suspended_user.status == UserStatus.SUSPENDED
        
        # Non-existent user
        with pytest.raises(ValueError, match="User not found"):
            UserService.suspend_user(db_session, uuid.uuid4())
    
    def test_unlock_user_account(self, db_session, sample_user):
        """Test user account unlock"""
        # Lock the account first
        sample_user.locked_until = datetime.utcnow() + timedelta(hours=1)
        sample_user.failed_login_attempts = "5"
        db_session.commit()
        
        unlocked_user = UserService.unlock_user_account(db_session, sample_user.id)
        
        assert unlocked_user.locked_until is None
        assert unlocked_user.failed_login_attempts == "0"
        
        # Non-existent user
        with pytest.raises(ValueError, match="User not found"):
            UserService.unlock_user_account(db_session, uuid.uuid4())
    
    def test_get_users_list(self, db_session):
        """Test getting users list with filters"""
        # Create test users
        admin_user = UserService.create_user(
            db_session, "admin", "admin@example.com", "password123",
            "Admin", "User", role=UserRole.ADMIN
        )
        admin_user.activate()
        
        manager_user = UserService.create_user(
            db_session, "manager", "manager@example.com", "password123",
            "Manager", "User", role=UserRole.MANAGER
        )
        manager_user.activate()
        
        regular_user = UserService.create_user(
            db_session, "regular", "regular@example.com", "password123",
            "Regular", "User", role=UserRole.USER
        )
        regular_user.deactivate()
        
        db_session.commit()
        
        # Test without filters
        all_users = UserService.get_users_list(db_session)
        assert len(all_users) >= 2  # Active users only by default
        
        # Test role filter
        admin_users = UserService.get_users_list(db_session, role_filter=UserRole.ADMIN)
        assert len(admin_users) == 1
        assert admin_users[0].username == "admin"
        
        # Test status filter
        active_users = UserService.get_users_list(db_session, status_filter=UserStatus.ACTIVE)
        active_usernames = [user.username for user in active_users]
        assert "admin" in active_usernames
        assert "manager" in active_usernames
        assert "regular" not in active_usernames
        
        # Test search term
        search_results = UserService.get_users_list(db_session, search_term="admin")
        assert len(search_results) == 1
        assert search_results[0].username == "admin"
        
        # Test include inactive
        all_including_inactive = UserService.get_users_list(
            db_session, include_inactive=True
        )
        assert len(all_including_inactive) >= 3
        
        # Test pagination
        paginated = UserService.get_users_list(db_session, skip=1, limit=1)
        assert len(paginated) == 1
    
    def test_get_users_count(self, db_session):
        """Test getting users count with filters"""
        # Create test users
        admin_user = UserService.create_user(
            db_session, "admin", "admin@example.com", "password123",
            "Admin", "User", role=UserRole.ADMIN
        )
        admin_user.activate()
        
        manager_user = UserService.create_user(
            db_session, "manager", "manager@example.com", "password123",
            "Manager", "User", role=UserRole.MANAGER
        )
        manager_user.activate()
        
        db_session.commit()
        
        # Test count without filters
        total_count = UserService.get_users_count(db_session)
        assert total_count >= 2
        
        # Test count with role filter
        admin_count = UserService.get_users_count(db_session, role_filter=UserRole.ADMIN)
        assert admin_count == 1
        
        # Test count with search term
        search_count = UserService.get_users_count(db_session, search_term="admin")
        assert search_count == 1
    
    def test_permission_management(self, db_session, sample_user):
        """Test permission assignment and removal"""
        # Create a permission
        permission = Permission(
            name="test.permission",
            description="Test permission",
            resource="test",
            action="permission"
        )
        permission.save(db_session)
        db_session.commit()
        
        # Assign permission
        success = UserService.assign_permission_to_user(
            db_session, sample_user.id, permission.id
        )
        assert success is True
        
        # Check permission is assigned
        user_permissions = UserService.get_user_permissions(db_session, sample_user.id)
        assert len(user_permissions) == 1
        assert user_permissions[0].name == "test.permission"
        
        # Remove permission
        success = UserService.remove_permission_from_user(
            db_session, sample_user.id, permission.id
        )
        assert success is True
        
        # Check permission is removed
        user_permissions = UserService.get_user_permissions(db_session, sample_user.id)
        assert len(user_permissions) == 0
        
        # Test with non-existent user
        with pytest.raises(ValueError, match="User not found"):
            UserService.assign_permission_to_user(
                db_session, uuid.uuid4(), permission.id
            )
        
        # Test with non-existent permission
        with pytest.raises(ValueError, match="Permission not found"):
            UserService.assign_permission_to_user(
                db_session, sample_user.id, uuid.uuid4()
            )
    
    def test_create_default_permissions(self, db_session):
        """Test creating default permissions"""
        permissions = UserService.create_default_permissions(db_session)
        
        # Should create multiple permissions
        assert len(permissions) > 0
        
        # Check some expected permissions exist
        permission_names = [p.name for p in permissions]
        assert "orders.create" in permission_names
        assert "orders.read" in permission_names
        assert "vendors.create" in permission_names
        assert "clients.create" in permission_names
        assert "users.create" in permission_names
        assert "system.admin" in permission_names
        
        # Running again should not create duplicates
        permissions_again = UserService.create_default_permissions(db_session)
        assert len(permissions_again) == 0  # No new permissions created