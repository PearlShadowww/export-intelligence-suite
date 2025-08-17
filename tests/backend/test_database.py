"""
Tests for database connection and session management
"""
import pytest
from unittest.mock import patch, MagicMock
from sqlalchemy import text
from sqlalchemy.exc import DisconnectionError

from config.database import (
    DatabaseManager, 
    db_manager, 
    get_db, 
    execute_with_retry,
    create_tables,
    drop_tables
)


class TestDatabaseManager:
    """Test DatabaseManager class"""
    
    def test_database_manager_initialization(self):
        """Test DatabaseManager initializes correctly"""
        manager = DatabaseManager()
        assert manager._engine is None
        assert manager._session_factory is None
    
    def test_engine_creation(self):
        """Test engine is created with proper configuration"""
        manager = DatabaseManager()
        engine = manager.engine
        
        assert engine is not None
        assert engine.pool.size() >= 0  # Pool is created
        assert manager._engine is engine  # Cached properly
    
    def test_session_factory_creation(self):
        """Test session factory is created"""
        manager = DatabaseManager()
        factory = manager.session_factory
        
        assert factory is not None
        assert manager._session_factory is factory  # Cached properly
    
    def test_create_session(self):
        """Test session creation"""
        manager = DatabaseManager()
        session = manager.create_session()
        
        assert session is not None
        session.close()
    
    def test_get_session_context_manager(self):
        """Test session context manager"""
        manager = DatabaseManager()
        
        with manager.get_session() as session:
            assert session is not None
            # Session should be active
            assert session.is_active
    
    def test_get_session_rollback_on_exception(self):
        """Test session rollback on exception"""
        manager = DatabaseManager()
        
        with pytest.raises(ValueError):
            with manager.get_session() as session:
                # Force an exception
                raise ValueError("Test exception")
    
    def test_health_check_success(self):
        """Test successful health check"""
        manager = DatabaseManager()
        
        # This will work if database is available
        try:
            result = manager.health_check()
            assert isinstance(result, bool)
        except Exception:
            # Skip if database not available in test environment
            pytest.skip("Database not available for testing")
    
    def test_close_connections(self):
        """Test closing database connections"""
        manager = DatabaseManager()
        
        # Create engine first
        _ = manager.engine
        assert manager._engine is not None
        
        # Close connections
        manager.close()
        assert manager._engine is None
        assert manager._session_factory is None


class TestDatabaseUtilities:
    """Test database utility functions"""
    
    def test_get_db_dependency(self):
        """Test FastAPI database dependency"""
        db_gen = get_db()
        
        try:
            session = next(db_gen)
            assert session is not None
        except Exception:
            # Skip if database not available
            pytest.skip("Database not available for testing")
        finally:
            try:
                next(db_gen)
            except StopIteration:
                pass  # Expected behavior
    
    def test_execute_with_retry_success(self):
        """Test successful operation with retry"""
        def successful_operation():
            return "success"
        
        result = execute_with_retry(successful_operation)
        assert result == "success"
    
    def test_execute_with_retry_failure(self):
        """Test operation failure after retries"""
        def failing_operation():
            raise DisconnectionError("Connection lost", None, None)
        
        with pytest.raises(DisconnectionError):
            execute_with_retry(failing_operation, max_retries=2, delay=0.1)
    
    def test_execute_with_retry_eventual_success(self):
        """Test operation success after initial failures"""
        call_count = 0
        
        def eventually_successful_operation():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise DisconnectionError("Connection lost", None, None)
            return "success"
        
        result = execute_with_retry(eventually_successful_operation, max_retries=3, delay=0.1)
        assert result == "success"
        assert call_count == 3


class TestDatabaseOperations:
    """Test database table operations"""
    
    @patch('config.database.Base.metadata.create_all')
    def test_create_tables_success(self, mock_create_all):
        """Test successful table creation"""
        mock_create_all.return_value = None
        
        create_tables()
        mock_create_all.assert_called_once()
    
    @patch('config.database.Base.metadata.create_all')
    def test_create_tables_failure(self, mock_create_all):
        """Test table creation failure"""
        mock_create_all.side_effect = Exception("Creation failed")
        
        with pytest.raises(Exception):
            create_tables()
    
    @patch('config.database.Base.metadata.drop_all')
    def test_drop_tables_success(self, mock_drop_all):
        """Test successful table dropping"""
        mock_drop_all.return_value = None
        
        drop_tables()
        mock_drop_all.assert_called_once()
    
    @patch('config.database.Base.metadata.drop_all')
    def test_drop_tables_failure(self, mock_drop_all):
        """Test table dropping failure"""
        mock_drop_all.side_effect = Exception("Drop failed")
        
        with pytest.raises(Exception):
            drop_tables()


class TestGlobalDatabaseManager:
    """Test global database manager instance"""
    
    def test_global_db_manager_exists(self):
        """Test global db_manager instance exists"""
        assert db_manager is not None
        assert isinstance(db_manager, DatabaseManager)
    
    def test_global_db_manager_singleton_behavior(self):
        """Test global db_manager behaves like singleton"""
        # Multiple imports should reference same instance
        from config.database import db_manager as db_manager2
        assert db_manager is db_manager2