"""
User management service for handling user operations and business logic.
"""

import uuid
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_

from backend.models.user import User, Permission, UserSession, UserRole, UserStatus
from backend.utils.auth_utils import AuthUtils


class UserService:
    """Service class for user management operations"""
    
    @staticmethod
    def create_user(
        db: Session,
        username: str,
        email: str,
        password: str,
        first_name: str,
        last_name: str,
        role: UserRole = UserRole.USER,
        phone: Optional[str] = None,
        created_by: Optional[uuid.UUID] = None
    ) -> User:
        """
        Create a new user.
        
        Args:
            db: Database session
            username: Unique username
            email: User email address
            password: Plain text password (will be hashed)
            first_name: User's first name
            last_name: User's last name
            role: User role (default: USER)
            phone: Optional phone number
            created_by: ID of user creating this user
            
        Returns:
            Created user object
            
        Raises:
            ValueError: If username or email already exists
        """
        # Check for existing username
        if UserService.get_user_by_username(db, username):
            raise ValueError("Username already exists")
        
        # Check for existing email
        if UserService.get_user_by_email(db, email):
            raise ValueError("Email already exists")
        
        # Hash password
        password_hash = AuthUtils.hash_password(password)
        
        # Create user
        user = User(
            username=username.lower(),
            email=email.lower(),
            password_hash=password_hash,
            first_name=first_name,
            last_name=last_name,
            phone=phone,
            role=role,
            status=UserStatus.PENDING
        )
        
        user.save(db, created_by)
        return user
    
    @staticmethod
    def get_user_by_id(db: Session, user_id: uuid.UUID, include_inactive: bool = False) -> Optional[User]:
        """
        Get user by ID.
        
        Args:
            db: Database session
            user_id: User UUID
            include_inactive: Whether to include inactive users
            
        Returns:
            User object or None
        """
        return User.get_by_id(db, user_id, include_inactive)
    
    @staticmethod
    def get_user_by_username(db: Session, username: str) -> Optional[User]:
        """
        Get user by username.
        
        Args:
            db: Database session
            username: Username to search for
            
        Returns:
            User object or None
        """
        return User.get_by_username(db, username)
    
    @staticmethod
    def get_user_by_email(db: Session, email: str) -> Optional[User]:
        """
        Get user by email.
        
        Args:
            db: Database session
            email: Email to search for
            
        Returns:
            User object or None
        """
        return User.get_by_email(db, email)
    
    @staticmethod
    def authenticate_user(db: Session, username: str, password: str) -> Optional[User]:
        """
        Authenticate user with username and password.
        
        Args:
            db: Database session
            username: Username
            password: Plain text password
            
        Returns:
            User object if authentication successful, None otherwise
        """
        user = UserService.get_user_by_username(db, username)
        
        if not user:
            return None
        
        if not AuthUtils.verify_password(password, user.password_hash):
            return None
        
        if not user.is_active_user:
            return None
        
        return user
    
    @staticmethod
    def update_user(
        db: Session,
        user_id: uuid.UUID,
        update_data: Dict[str, Any],
        updated_by: Optional[uuid.UUID] = None
    ) -> User:
        """
        Update user information.
        
        Args:
            db: Database session
            user_id: User UUID
            update_data: Dictionary of fields to update
            updated_by: ID of user performing the update
            
        Returns:
            Updated user object
            
        Raises:
            ValueError: If user not found
        """
        user = UserService.get_user_by_id(db, user_id)
        if not user:
            raise ValueError("User not found")
        
        # Remove sensitive fields from update
        sensitive_fields = ['id', 'password_hash', 'created_at', 'created_by']
        filtered_data = {k: v for k, v in update_data.items() if k not in sensitive_fields}
        
        user.update_from_dict(filtered_data)
        user.updated_by = updated_by
        
        db.commit()
        return user
    
    @staticmethod
    def change_user_password(
        db: Session,
        user_id: uuid.UUID,
        current_password: str,
        new_password: str
    ) -> bool:
        """
        Change user password.
        
        Args:
            db: Database session
            user_id: User UUID
            current_password: Current password for verification
            new_password: New password
            
        Returns:
            True if password changed successfully
            
        Raises:
            ValueError: If user not found or current password incorrect
        """
        user = UserService.get_user_by_id(db, user_id)
        if not user:
            raise ValueError("User not found")
        
        if not AuthUtils.verify_password(current_password, user.password_hash):
            raise ValueError("Current password is incorrect")
        
        user.password_hash = AuthUtils.hash_password(new_password)
        db.commit()
        
        return True
    
    @staticmethod
    def reset_user_password(
        db: Session,
        user_id: uuid.UUID,
        new_password: str,
        reset_by: Optional[uuid.UUID] = None
    ) -> bool:
        """
        Reset user password (admin function).
        
        Args:
            db: Database session
            user_id: User UUID
            new_password: New password
            reset_by: ID of admin performing the reset
            
        Returns:
            True if password reset successfully
            
        Raises:
            ValueError: If user not found
        """
        user = UserService.get_user_by_id(db, user_id)
        if not user:
            raise ValueError("User not found")
        
        user.password_hash = AuthUtils.hash_password(new_password)
        user.clear_password_reset_token()
        user.unlock_account()
        user.updated_by = reset_by
        
        db.commit()
        return True
    
    @staticmethod
    def activate_user(
        db: Session,
        user_id: uuid.UUID,
        activated_by: Optional[uuid.UUID] = None
    ) -> User:
        """
        Activate a user account.
        
        Args:
            db: Database session
            user_id: User UUID
            activated_by: ID of user performing the activation
            
        Returns:
            Activated user object
            
        Raises:
            ValueError: If user not found
        """
        user = UserService.get_user_by_id(db, user_id, include_inactive=True)
        if not user:
            raise ValueError("User not found")
        
        user.activate()
        user.updated_by = activated_by
        
        db.commit()
        return user
    
    @staticmethod
    def deactivate_user(
        db: Session,
        user_id: uuid.UUID,
        deactivated_by: Optional[uuid.UUID] = None
    ) -> User:
        """
        Deactivate a user account.
        
        Args:
            db: Database session
            user_id: User UUID
            deactivated_by: ID of user performing the deactivation
            
        Returns:
            Deactivated user object
            
        Raises:
            ValueError: If user not found
        """
        user = UserService.get_user_by_id(db, user_id)
        if not user:
            raise ValueError("User not found")
        
        user.deactivate()
        user.updated_by = deactivated_by
        
        db.commit()
        return user
    
    @staticmethod
    def suspend_user(
        db: Session,
        user_id: uuid.UUID,
        suspended_by: Optional[uuid.UUID] = None
    ) -> User:
        """
        Suspend a user account.
        
        Args:
            db: Database session
            user_id: User UUID
            suspended_by: ID of user performing the suspension
            
        Returns:
            Suspended user object
            
        Raises:
            ValueError: If user not found
        """
        user = UserService.get_user_by_id(db, user_id)
        if not user:
            raise ValueError("User not found")
        
        user.suspend()
        user.updated_by = suspended_by
        
        db.commit()
        return user
    
    @staticmethod
    def unlock_user_account(
        db: Session,
        user_id: uuid.UUID,
        unlocked_by: Optional[uuid.UUID] = None
    ) -> User:
        """
        Unlock a locked user account.
        
        Args:
            db: Database session
            user_id: User UUID
            unlocked_by: ID of user performing the unlock
            
        Returns:
            Unlocked user object
            
        Raises:
            ValueError: If user not found
        """
        user = UserService.get_user_by_id(db, user_id)
        if not user:
            raise ValueError("User not found")
        
        user.unlock_account()
        user.updated_by = unlocked_by
        
        db.commit()
        return user
    
    @staticmethod
    def get_users_list(
        db: Session,
        skip: int = 0,
        limit: int = 100,
        role_filter: Optional[UserRole] = None,
        status_filter: Optional[UserStatus] = None,
        search_term: Optional[str] = None,
        include_inactive: bool = False
    ) -> List[User]:
        """
        Get paginated list of users with optional filters.
        
        Args:
            db: Database session
            skip: Number of records to skip
            limit: Maximum number of records to return
            role_filter: Filter by user role
            status_filter: Filter by user status
            search_term: Search in username, email, first_name, last_name
            include_inactive: Whether to include inactive users
            
        Returns:
            List of users
        """
        query = db.query(User)
        
        # Apply active filter
        if not include_inactive:
            query = query.filter(User.is_active == True)
        
        # Apply role filter
        if role_filter:
            query = query.filter(User.role == role_filter)
        
        # Apply status filter
        if status_filter:
            query = query.filter(User.status == status_filter)
        
        # Apply search filter
        if search_term:
            search_pattern = f"%{search_term}%"
            query = query.filter(
                or_(
                    User.username.ilike(search_pattern),
                    User.email.ilike(search_pattern),
                    User.first_name.ilike(search_pattern),
                    User.last_name.ilike(search_pattern)
                )
            )
        
        return query.offset(skip).limit(limit).all()
    
    @staticmethod
    def get_users_count(
        db: Session,
        role_filter: Optional[UserRole] = None,
        status_filter: Optional[UserStatus] = None,
        search_term: Optional[str] = None,
        include_inactive: bool = False
    ) -> int:
        """
        Get count of users with optional filters.
        
        Args:
            db: Database session
            role_filter: Filter by user role
            status_filter: Filter by user status
            search_term: Search in username, email, first_name, last_name
            include_inactive: Whether to include inactive users
            
        Returns:
            Count of users matching filters
        """
        query = db.query(User)
        
        # Apply active filter
        if not include_inactive:
            query = query.filter(User.is_active == True)
        
        # Apply role filter
        if role_filter:
            query = query.filter(User.role == role_filter)
        
        # Apply status filter
        if status_filter:
            query = query.filter(User.status == status_filter)
        
        # Apply search filter
        if search_term:
            search_pattern = f"%{search_term}%"
            query = query.filter(
                or_(
                    User.username.ilike(search_pattern),
                    User.email.ilike(search_pattern),
                    User.first_name.ilike(search_pattern),
                    User.last_name.ilike(search_pattern)
                )
            )
        
        return query.count()
    
    @staticmethod
    def assign_permission_to_user(
        db: Session,
        user_id: uuid.UUID,
        permission_id: uuid.UUID,
        assigned_by: Optional[uuid.UUID] = None
    ) -> bool:
        """
        Assign a permission to a user.
        
        Args:
            db: Database session
            user_id: User UUID
            permission_id: Permission UUID
            assigned_by: ID of user performing the assignment
            
        Returns:
            True if permission assigned successfully
            
        Raises:
            ValueError: If user or permission not found
        """
        user = UserService.get_user_by_id(db, user_id)
        if not user:
            raise ValueError("User not found")
        
        permission = db.query(Permission).filter(Permission.id == permission_id).first()
        if not permission:
            raise ValueError("Permission not found")
        
        user.add_permission(permission)
        user.updated_by = assigned_by
        
        db.commit()
        return True
    
    @staticmethod
    def remove_permission_from_user(
        db: Session,
        user_id: uuid.UUID,
        permission_id: uuid.UUID,
        removed_by: Optional[uuid.UUID] = None
    ) -> bool:
        """
        Remove a permission from a user.
        
        Args:
            db: Database session
            user_id: User UUID
            permission_id: Permission UUID
            removed_by: ID of user performing the removal
            
        Returns:
            True if permission removed successfully
            
        Raises:
            ValueError: If user or permission not found
        """
        user = UserService.get_user_by_id(db, user_id)
        if not user:
            raise ValueError("User not found")
        
        permission = db.query(Permission).filter(Permission.id == permission_id).first()
        if not permission:
            raise ValueError("Permission not found")
        
        user.remove_permission(permission)
        user.updated_by = removed_by
        
        db.commit()
        return True
    
    @staticmethod
    def get_user_permissions(db: Session, user_id: uuid.UUID) -> List[Permission]:
        """
        Get all permissions for a user.
        
        Args:
            db: Database session
            user_id: User UUID
            
        Returns:
            List of permissions
            
        Raises:
            ValueError: If user not found
        """
        user = UserService.get_user_by_id(db, user_id)
        if not user:
            raise ValueError("User not found")
        
        return user.permissions
    
    @staticmethod
    def create_default_permissions(db: Session) -> List[Permission]:
        """
        Create default permissions for the system.
        
        Args:
            db: Database session
            
        Returns:
            List of created permissions
        """
        default_permissions = [
            # Order permissions
            ("orders.create", "Create new orders", "orders", "create"),
            ("orders.read", "View orders", "orders", "read"),
            ("orders.update", "Update orders", "orders", "update"),
            ("orders.delete", "Delete orders", "orders", "delete"),
            ("orders.*", "All order permissions", "orders", "*"),
            
            # Vendor permissions
            ("vendors.create", "Create new vendors", "vendors", "create"),
            ("vendors.read", "View vendors", "vendors", "read"),
            ("vendors.update", "Update vendors", "vendors", "update"),
            ("vendors.delete", "Delete vendors", "vendors", "delete"),
            ("vendors.*", "All vendor permissions", "vendors", "*"),
            
            # Client permissions
            ("clients.create", "Create new clients", "clients", "create"),
            ("clients.read", "View clients", "clients", "read"),
            ("clients.update", "Update clients", "clients", "update"),
            ("clients.delete", "Delete clients", "clients", "delete"),
            ("clients.*", "All client permissions", "clients", "*"),
            
            # Product permissions
            ("products.create", "Create new products", "products", "create"),
            ("products.read", "View products", "products", "read"),
            ("products.update", "Update products", "products", "update"),
            ("products.delete", "Delete products", "products", "delete"),
            ("products.*", "All product permissions", "products", "*"),
            
            # Document permissions
            ("documents.create", "Upload documents", "documents", "create"),
            ("documents.read", "View documents", "documents", "read"),
            ("documents.update", "Update documents", "documents", "update"),
            ("documents.delete", "Delete documents", "documents", "delete"),
            ("documents.*", "All document permissions", "documents", "*"),
            
            # User management permissions
            ("users.create", "Create new users", "users", "create"),
            ("users.read", "View users", "users", "read"),
            ("users.update", "Update users", "users", "update"),
            ("users.delete", "Delete users", "users", "delete"),
            ("users.*", "All user permissions", "users", "*"),
            
            # System permissions
            ("system.admin", "System administration", "system", "admin"),
            ("system.settings", "Manage system settings", "system", "settings"),
            ("system.reports", "Generate reports", "system", "reports"),
        ]
        
        created_permissions = []
        
        for name, description, resource, action in default_permissions:
            # Check if permission already exists
            existing = db.query(Permission).filter(Permission.name == name).first()
            if not existing:
                permission = Permission(
                    name=name,
                    description=description,
                    resource=resource,
                    action=action
                )
                permission.save(db)
                created_permissions.append(permission)
        
        db.commit()
        return created_permissions