"""
Security middleware for request validation, authentication, and authorization.
"""

from typing import Optional, List
from fastapi import HTTPException, status, Depends, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from backend.utils.auth_utils import AuthUtils, session_manager
from config.database import get_db

# HTTP Bearer token scheme
security = HTTPBearer()

class SecurityMiddleware:
    """Security middleware for authentication and authorization"""
    
    @staticmethod
    async def get_current_user_id(
        credentials: HTTPAuthorizationCredentials = Depends(security),
        db: Session = Depends(get_db)
    ) -> str:
        """
        Extract and validate current user from JWT token.
        
        Args:
            credentials: HTTP Bearer credentials
            db: Database session
            
        Returns:
            Current user ID
            
        Raises:
            HTTPException: If authentication fails
        """
        token = credentials.credentials
        
        # Check if token is blacklisted
        if session_manager.is_token_blacklisted(token):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token has been revoked",
                headers={"WWW-Authenticate": "Bearer"},
            )
        
        # Verify and extract user ID from token
        user_id = AuthUtils.extract_user_id_from_token(token)
        
        # TODO: Verify user exists in database when User model is implemented
        # This will be completed in task 3.2
        
        return user_id
    
    @staticmethod
    async def get_current_active_user(
        current_user_id: str = Depends(get_current_user_id),
        db: Session = Depends(get_db)
    ) -> str:
        """
        Get current active user, ensuring they are not disabled.
        
        Args:
            current_user_id: Current user ID from token
            db: Database session
            
        Returns:
            Active user ID
            
        Raises:
            HTTPException: If user is inactive or not found
        """
        # TODO: Check if user is active in database when User model is implemented
        # This will be completed in task 3.2
        
        return current_user_id
    
    @staticmethod
    def require_permissions(required_permissions: List[str]):
        """
        Decorator factory for requiring specific permissions.
        
        Args:
            required_permissions: List of required permission names
            
        Returns:
            Dependency function that validates permissions
        """
        async def permission_checker(
            current_user_id: str = Depends(get_current_active_user),
            db: Session = Depends(get_db)
        ) -> str:
            """
            Check if current user has required permissions.
            
            Args:
                current_user_id: Current user ID
                db: Database session
                
            Returns:
                User ID if permissions are valid
                
            Raises:
                HTTPException: If user lacks required permissions
            """
            # TODO: Implement permission checking when User/Role models are implemented
            # This will be completed in task 3.2
            
            return current_user_id
        
        return permission_checker
    
    @staticmethod
    def require_roles(required_roles: List[str]):
        """
        Decorator factory for requiring specific roles.
        
        Args:
            required_roles: List of required role names
            
        Returns:
            Dependency function that validates roles
        """
        async def role_checker(
            current_user_id: str = Depends(get_current_active_user),
            db: Session = Depends(get_db)
        ) -> str:
            """
            Check if current user has required roles.
            
            Args:
                current_user_id: Current user ID
                db: Database session
                
            Returns:
                User ID if roles are valid
                
            Raises:
                HTTPException: If user lacks required roles
            """
            # TODO: Implement role checking when User/Role models are implemented
            # This will be completed in task 3.2
            
            return current_user_id
        
        return role_checker


class RequestValidationMiddleware:
    """Middleware for general request validation and security"""
    
    @staticmethod
    async def validate_request_size(request: Request) -> None:
        """
        Validate request size to prevent DoS attacks.
        
        Args:
            request: FastAPI request object
            
        Raises:
            HTTPException: If request is too large
        """
        content_length = request.headers.get("content-length")
        if content_length:
            content_length = int(content_length)
            max_size = 50 * 1024 * 1024  # 50MB max request size
            if content_length > max_size:
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail="Request too large"
                )
    
    @staticmethod
    async def validate_content_type(request: Request, allowed_types: List[str]) -> None:
        """
        Validate request content type.
        
        Args:
            request: FastAPI request object
            allowed_types: List of allowed content types
            
        Raises:
            HTTPException: If content type is not allowed
        """
        content_type = request.headers.get("content-type", "").split(";")[0]
        if content_type not in allowed_types:
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail=f"Content type {content_type} not supported"
            )
    
    @staticmethod
    async def validate_user_agent(request: Request) -> None:
        """
        Validate user agent to block suspicious requests.
        
        Args:
            request: FastAPI request object
            
        Raises:
            HTTPException: If user agent is suspicious or missing
        """
        user_agent = request.headers.get("user-agent", "")
        
        # Block requests without user agent
        if not user_agent:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="User agent required"
            )
        
        # Block known malicious user agents
        blocked_agents = [
            "sqlmap",
            "nikto",
            "nmap",
            "masscan",
            "curl/7.0",  # Block very old curl versions
        ]
        
        user_agent_lower = user_agent.lower()
        for blocked in blocked_agents:
            if blocked in user_agent_lower:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied"
                )
    
    @staticmethod
    async def rate_limit_check(request: Request, user_id: Optional[str] = None) -> None:
        """
        Basic rate limiting check.
        
        Args:
            request: FastAPI request object
            user_id: Optional user ID for user-specific rate limiting
            
        Note:
            This is a basic implementation. In production, use Redis-based rate limiting.
        """
        # TODO: Implement proper rate limiting with Redis
        # For now, this is a placeholder that can be extended
        pass


# Convenience functions for common security checks
async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
) -> str:
    """Convenience function to get current authenticated user"""
    return await SecurityMiddleware.get_current_user_id(credentials, db)

async def get_current_active_user(
    current_user_id: str = Depends(get_current_user),
    db: Session = Depends(get_db)
) -> str:
    """Convenience function to get current active user"""
    return await SecurityMiddleware.get_current_active_user(current_user_id, db)

# Common permission decorators
require_admin = SecurityMiddleware.require_roles(["admin"])
require_manager = SecurityMiddleware.require_roles(["admin", "manager"])
require_user = SecurityMiddleware.require_roles(["admin", "manager", "user"])