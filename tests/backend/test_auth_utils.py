"""
Tests for authentication utilities.
"""

import pytest
from datetime import datetime, timedelta
from fastapi import HTTPException
from backend.utils.auth_utils import AuthUtils, SessionManager


class TestAuthUtils:
    """Test cases for AuthUtils class"""
    
    def test_hash_password(self):
        """Test password hashing"""
        password = "test_password_123"
        hashed = AuthUtils.hash_password(password)
        
        # Hash should be different from original password
        assert hashed != password
        # Hash should be a string
        assert isinstance(hashed, str)
        # Hash should not be empty
        assert len(hashed) > 0
    
    def test_verify_password_correct(self):
        """Test password verification with correct password"""
        password = "test_password_123"
        hashed = AuthUtils.hash_password(password)
        
        # Correct password should verify
        assert AuthUtils.verify_password(password, hashed) is True
    
    def test_verify_password_incorrect(self):
        """Test password verification with incorrect password"""
        password = "test_password_123"
        wrong_password = "wrong_password"
        hashed = AuthUtils.hash_password(password)
        
        # Wrong password should not verify
        assert AuthUtils.verify_password(wrong_password, hashed) is False
    
    def test_create_access_token(self):
        """Test JWT access token creation"""
        data = {"sub": "user123", "role": "admin"}
        token = AuthUtils.create_access_token(data)
        
        # Token should be a string
        assert isinstance(token, str)
        # Token should not be empty
        assert len(token) > 0
        # Token should contain dots (JWT format)
        assert token.count('.') == 2
    
    def test_create_access_token_with_expiry(self):
        """Test JWT access token creation with custom expiry"""
        data = {"sub": "user123"}
        expires_delta = timedelta(minutes=60)
        token = AuthUtils.create_access_token(data, expires_delta)
        
        # Should create valid token
        assert isinstance(token, str)
        assert len(token) > 0
    
    def test_create_refresh_token(self):
        """Test JWT refresh token creation"""
        data = {"sub": "user123"}
        token = AuthUtils.create_refresh_token(data)
        
        # Token should be a string
        assert isinstance(token, str)
        # Token should not be empty
        assert len(token) > 0
        # Token should contain dots (JWT format)
        assert token.count('.') == 2
    
    def test_verify_token_valid(self):
        """Test token verification with valid token"""
        data = {"sub": "user123", "role": "admin"}
        token = AuthUtils.create_access_token(data)
        
        # Should successfully verify and return payload
        payload = AuthUtils.verify_token(token)
        assert payload["sub"] == "user123"
        assert payload["role"] == "admin"
        assert "exp" in payload
    
    def test_verify_token_invalid(self):
        """Test token verification with invalid token"""
        invalid_token = "invalid.token.here"
        
        # Should raise HTTPException for invalid token
        with pytest.raises(HTTPException) as exc_info:
            AuthUtils.verify_token(invalid_token)
        
        assert exc_info.value.status_code == 401
        assert "Could not validate credentials" in exc_info.value.detail
    
    def test_extract_user_id_from_token(self):
        """Test user ID extraction from token"""
        user_id = "user123"
        data = {"sub": user_id}
        token = AuthUtils.create_access_token(data)
        
        # Should extract correct user ID
        extracted_id = AuthUtils.extract_user_id_from_token(token)
        assert extracted_id == user_id
    
    def test_extract_user_id_from_token_no_sub(self):
        """Test user ID extraction from token without sub claim"""
        data = {"role": "admin"}  # No 'sub' claim
        token = AuthUtils.create_access_token(data)
        
        # Should raise HTTPException when no 'sub' claim
        with pytest.raises(HTTPException) as exc_info:
            AuthUtils.extract_user_id_from_token(token)
        
        assert exc_info.value.status_code == 401
    
    def test_is_token_expired_valid(self):
        """Test token expiration check with valid token"""
        data = {"sub": "user123"}
        token = AuthUtils.create_access_token(data)
        
        # Fresh token should not be expired
        assert AuthUtils.is_token_expired(token) is False
    
    def test_is_token_expired_invalid(self):
        """Test token expiration check with invalid token"""
        invalid_token = "invalid.token.here"
        
        # Invalid token should be considered expired
        assert AuthUtils.is_token_expired(invalid_token) is True


class TestSessionManager:
    """Test cases for SessionManager class"""
    
    def setup_method(self):
        """Set up test session manager"""
        self.session_manager = SessionManager()
    
    def test_blacklist_token(self):
        """Test token blacklisting"""
        token = "test.token.here"
        
        # Initially token should not be blacklisted
        assert self.session_manager.is_token_blacklisted(token) is False
        
        # After blacklisting, should return True
        self.session_manager.blacklist_token(token)
        assert self.session_manager.is_token_blacklisted(token) is True
    
    def test_create_session(self):
        """Test session creation"""
        user_id = "user123"
        token = "test.token.here"
        user_agent = "TestAgent/1.0"
        ip_address = "192.168.1.1"
        
        session_id = self.session_manager.create_session(
            user_id, token, user_agent, ip_address
        )
        
        # Should return a session ID
        assert isinstance(session_id, str)
        assert len(session_id) > 0
        assert user_id in session_id
    
    def test_update_session_activity(self):
        """Test session activity update"""
        user_id = "user123"
        token = "test.token.here"
        
        session_id = self.session_manager.create_session(user_id, token)
        
        # Should not raise any errors
        self.session_manager.update_session_activity(session_id)
        
        # Should handle non-existent session gracefully
        self.session_manager.update_session_activity("non_existent_session")
    
    def test_invalidate_session(self):
        """Test session invalidation"""
        user_id = "user123"
        token = "test.token.here"
        
        session_id = self.session_manager.create_session(user_id, token)
        
        # Token should not be blacklisted initially
        assert self.session_manager.is_token_blacklisted(token) is False
        
        # After invalidating session, token should be blacklisted
        self.session_manager.invalidate_session(session_id)
        assert self.session_manager.is_token_blacklisted(token) is True
    
    def test_get_user_sessions(self):
        """Test getting user sessions"""
        user_id = "user123"
        token1 = "test.token.1"
        token2 = "test.token.2"
        
        # Create multiple sessions for the same user
        session_id1 = self.session_manager.create_session(user_id, token1)
        session_id2 = self.session_manager.create_session(user_id, token2)
        
        # Should return both sessions
        sessions = self.session_manager.get_user_sessions(user_id)
        assert len(sessions) == 2
        
        # Should return empty list for non-existent user
        empty_sessions = self.session_manager.get_user_sessions("non_existent_user")
        assert len(empty_sessions) == 0
    
    def test_cleanup_expired_sessions(self):
        """Test cleanup of expired sessions"""
        user_id = "user123"
        token = "test.token.here"
        
        session_id = self.session_manager.create_session(user_id, token)
        
        # Manually set last activity to old timestamp to simulate expiration
        if session_id in self.session_manager._active_sessions:
            old_time = datetime.utcnow() - timedelta(days=2)
            self.session_manager._active_sessions[session_id]["last_activity"] = old_time
        
        # Run cleanup
        self.session_manager.cleanup_expired_sessions()
        
        # Session should be removed and token blacklisted
        assert self.session_manager.is_token_blacklisted(token) is True
        sessions = self.session_manager.get_user_sessions(user_id)
        assert len(sessions) == 0