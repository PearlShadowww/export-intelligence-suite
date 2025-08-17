"""
Authentication utilities for password hashing, JWT token management, and session handling.
"""

import os
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from passlib.context import CryptContext
from jose import JWTError, jwt
from fastapi import HTTPException, status
from config.settings import settings

# Password hashing context
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

class AuthUtils:
    """Utility class for authentication operations"""
    
    @staticmethod
    def hash_password(password: str) -> str:
        """
        Hash a password using bcrypt.
        
        Args:
            password: Plain text password to hash
            
        Returns:
            Hashed password string
        """
        return pwd_context.hash(password)
    
    @staticmethod
    def verify_password(plain_password: str, hashed_password: str) -> bool:
        """
        Verify a password against its hash.
        
        Args:
            plain_password: Plain text password to verify
            hashed_password: Stored hashed password
            
        Returns:
            True if password matches, False otherwise
        """
        return pwd_context.verify(plain_password, hashed_password)
    
    @staticmethod
    def create_access_token(data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
        """
        Create a JWT access token.
        
        Args:
            data: Data to encode in the token
            expires_delta: Optional custom expiration time
            
        Returns:
            Encoded JWT token string
        """
        to_encode = data.copy()
        
        if expires_delta:
            expire = datetime.utcnow() + expires_delta
        else:
            expire = datetime.utcnow() + timedelta(minutes=settings.access_token_expire_minutes)
        
        to_encode.update({"exp": expire})
        encoded_jwt = jwt.encode(to_encode, settings.secret_key, algorithm=settings.algorithm)
        return encoded_jwt
    
    @staticmethod
    def create_refresh_token(data: Dict[str, Any]) -> str:
        """
        Create a JWT refresh token with longer expiration.
        
        Args:
            data: Data to encode in the token
            
        Returns:
            Encoded JWT refresh token string
        """
        to_encode = data.copy()
        expire = datetime.utcnow() + timedelta(days=7)  # Refresh tokens last 7 days
        to_encode.update({"exp": expire, "type": "refresh"})
        encoded_jwt = jwt.encode(to_encode, settings.secret_key, algorithm=settings.algorithm)
        return encoded_jwt
    
    @staticmethod
    def verify_token(token: str) -> Dict[str, Any]:
        """
        Verify and decode a JWT token.
        
        Args:
            token: JWT token to verify
            
        Returns:
            Decoded token payload
            
        Raises:
            HTTPException: If token is invalid or expired
        """
        try:
            payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
            return payload
        except JWTError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Could not validate credentials",
                headers={"WWW-Authenticate": "Bearer"},
            )
    
    @staticmethod
    def extract_user_id_from_token(token: str) -> str:
        """
        Extract user ID from JWT token.
        
        Args:
            token: JWT token
            
        Returns:
            User ID from token
            
        Raises:
            HTTPException: If token is invalid or doesn't contain user ID
        """
        payload = AuthUtils.verify_token(token)
        user_id: str = payload.get("sub")
        if user_id is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Could not validate credentials",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return user_id
    
    @staticmethod
    def is_token_expired(token: str) -> bool:
        """
        Check if a token is expired without raising an exception.
        
        Args:
            token: JWT token to check
            
        Returns:
            True if token is expired, False otherwise
        """
        try:
            payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
            exp = payload.get("exp")
            if exp is None:
                return True
            return datetime.utcnow() > datetime.fromtimestamp(exp)
        except JWTError:
            return True


class SessionManager:
    """Manages user sessions and token blacklisting"""
    
    def __init__(self):
        # In production, this should use Redis or a database
        # For now, using in-memory storage for simplicity
        self._blacklisted_tokens = set()
        self._active_sessions = {}
    
    def blacklist_token(self, token: str) -> None:
        """
        Add a token to the blacklist (for logout functionality).
        
        Args:
            token: JWT token to blacklist
        """
        self._blacklisted_tokens.add(token)
    
    def is_token_blacklisted(self, token: str) -> bool:
        """
        Check if a token is blacklisted.
        
        Args:
            token: JWT token to check
            
        Returns:
            True if token is blacklisted, False otherwise
        """
        return token in self._blacklisted_tokens
    
    def create_session(self, user_id: str, token: str, user_agent: str = None, ip_address: str = None) -> str:
        """
        Create a new user session.
        
        Args:
            user_id: User identifier
            token: JWT access token
            user_agent: User agent string from request
            ip_address: IP address of the client
            
        Returns:
            Session ID
        """
        session_id = f"{user_id}_{datetime.utcnow().timestamp()}"
        self._active_sessions[session_id] = {
            "user_id": user_id,
            "token": token,
            "created_at": datetime.utcnow(),
            "user_agent": user_agent,
            "ip_address": ip_address,
            "last_activity": datetime.utcnow()
        }
        return session_id
    
    def update_session_activity(self, session_id: str) -> None:
        """
        Update the last activity timestamp for a session.
        
        Args:
            session_id: Session identifier
        """
        if session_id in self._active_sessions:
            self._active_sessions[session_id]["last_activity"] = datetime.utcnow()
    
    def invalidate_session(self, session_id: str) -> None:
        """
        Invalidate a user session.
        
        Args:
            session_id: Session identifier to invalidate
        """
        if session_id in self._active_sessions:
            # Blacklist the token associated with this session
            token = self._active_sessions[session_id]["token"]
            self.blacklist_token(token)
            del self._active_sessions[session_id]
    
    def get_user_sessions(self, user_id: str) -> list:
        """
        Get all active sessions for a user.
        
        Args:
            user_id: User identifier
            
        Returns:
            List of active sessions for the user
        """
        return [
            session for session in self._active_sessions.values()
            if session["user_id"] == user_id
        ]
    
    def cleanup_expired_sessions(self) -> None:
        """
        Remove expired sessions from memory.
        Should be called periodically by a background task.
        """
        current_time = datetime.utcnow()
        expired_sessions = []
        
        for session_id, session in self._active_sessions.items():
            # Consider sessions inactive after 24 hours of no activity
            if (current_time - session["last_activity"]).total_seconds() > 86400:
                expired_sessions.append(session_id)
        
        for session_id in expired_sessions:
            self.invalidate_session(session_id)


# Global session manager instance
session_manager = SessionManager()