"""
Tests for base model classes and mixins
"""
import uuid
import pytest
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch
from sqlalchemy import Column, String, create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.models.base import (
    BaseModel, 
    TimestampMixin, 
    AuditMixin, 
    SoftDeleteMixin,
    MetadataMixin,
    ActiveRecordQuery
)
from config.database import Base


# Test model for testing purposes
class TestModel(BaseModel):
    __tablename__ = 'test_models'
    
    name = Column(String(100), nullable=False)
    description = Column(String(500))


class TestModelWithMetadata(BaseModel, MetadataMixin):
    __tablename__ = 'test_models_with_metadata'
    
    name = Column(String(100), nullable=False)


@pytest.fixture
def in_memory_db():
    """Create in-memory SQLite database for testing"""
    engine = create_engine(
        "sqlite:///:memory:",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False}
    )
    
    # Create tables
    Base.metadata.create_all(engine)
    
    # Create session
    SessionLocal = sessionmaker(bind=engine)
    session = SessionLocal()
    
    yield session
    
    session.close()


class TestTimestampMixin:
    """Test TimestampMixin functionality"""
    
    def test_timestamp_fields_exist(self):
        """Test that timestamp fields are added to model"""
        model = TestModel(name="Test")
        
        assert hasattr(model, 'created_at')
        assert hasattr(model, 'updated_at')
    
    def test_timestamp_defaults(self, in_memory_db):
        """Test that timestamps are set automatically"""
        model = TestModel(name="Test")
        in_memory_db.add(model)
        in_memory_db.commit()
        
        assert model.created_at is not None
        assert model.updated_at is not None
        assert isinstance(model.created_at, datetime)
        assert isinstance(model.updated_at, datetime)
    
    def test_updated_at_changes_on_update(self, in_memory_db):
        """Test that updated_at changes when model is updated"""
        model = TestModel(name="Test")
        in_memory_db.add(model)
        in_memory_db.commit()
        
        original_updated_at = model.updated_at
        
        # Small delay to ensure timestamp difference
        import time
        time.sleep(0.01)
        
        model.name = "Updated Test"
        in_memory_db.commit()
        
        assert model.updated_at > original_updated_at


class TestAuditMixin:
    """Test AuditMixin functionality"""
    
    def test_audit_fields_exist(self):
        """Test that audit fields are added to model"""
        model = TestModel(name="Test")
        
        assert hasattr(model, 'created_by')
        assert hasattr(model, 'updated_by')
    
    def test_audit_fields_can_be_set(self, in_memory_db):
        """Test that audit fields can be set"""
        user_id = uuid.uuid4()
        model = TestModel(name="Test", created_by=user_id, updated_by=user_id)
        in_memory_db.add(model)
        in_memory_db.commit()
        
        assert model.created_by == user_id
        assert model.updated_by == user_id


class TestSoftDeleteMixin:
    """Test SoftDeleteMixin functionality"""
    
    def test_soft_delete_fields_exist(self):
        """Test that soft delete fields are added to model"""
        model = TestModel(name="Test")
        
        assert hasattr(model, 'is_active')
        assert hasattr(model, 'deleted_at')
        assert hasattr(model, 'deleted_by')
    
    def test_is_active_default(self, in_memory_db):
        """Test that is_active defaults to True"""
        model = TestModel(name="Test")
        in_memory_db.add(model)
        in_memory_db.commit()
        
        assert model.is_active is True
        assert model.deleted_at is None
        assert model.deleted_by is None
    
    def test_soft_delete_method(self, in_memory_db):
        """Test soft delete functionality"""
        user_id = uuid.uuid4()
        model = TestModel(name="Test")
        in_memory_db.add(model)
        in_memory_db.commit()
        
        model.soft_delete(user_id)
        in_memory_db.commit()
        
        assert model.is_active is False
        assert model.deleted_at is not None
        assert model.deleted_by == user_id
    
    def test_restore_method(self, in_memory_db):
        """Test restore functionality"""
        user_id = uuid.uuid4()
        model = TestModel(name="Test")
        in_memory_db.add(model)
        in_memory_db.commit()
        
        # Soft delete first
        model.soft_delete(user_id)
        in_memory_db.commit()
        
        # Then restore
        model.restore()
        in_memory_db.commit()
        
        assert model.is_active is True
        assert model.deleted_at is None
        assert model.deleted_by is None


class TestBaseModel:
    """Test BaseModel functionality"""
    
    def test_base_model_has_id(self):
        """Test that BaseModel has UUID primary key"""
        model = TestModel(name="Test")
        
        assert hasattr(model, 'id')
        assert isinstance(model.id, uuid.UUID)
    
    def test_base_model_repr(self):
        """Test string representation of BaseModel"""
        model = TestModel(name="Test")
        repr_str = repr(model)
        
        assert "TestModel" in repr_str
        assert str(model.id) in repr_str
    
    def test_to_dict_method(self, in_memory_db):
        """Test to_dict conversion"""
        model = TestModel(name="Test", description="Test description")
        in_memory_db.add(model)
        in_memory_db.commit()
        
        result = model.to_dict()
        
        assert isinstance(result, dict)
        assert result['name'] == "Test"
        assert result['description'] == "Test description"
        assert 'id' in result
        assert 'created_at' in result
        assert 'updated_at' in result
    
    def test_to_dict_with_exclusions(self, in_memory_db):
        """Test to_dict with field exclusions"""
        model = TestModel(name="Test", description="Test description")
        in_memory_db.add(model)
        in_memory_db.commit()
        
        result = model.to_dict(exclude_fields=['description', 'created_at'])
        
        assert 'name' in result
        assert 'description' not in result
        assert 'created_at' not in result
        assert 'id' in result
    
    def test_update_from_dict_method(self):
        """Test update_from_dict functionality"""
        model = TestModel(name="Original", description="Original description")
        
        update_data = {
            'name': 'Updated',
            'description': 'Updated description',
            'id': uuid.uuid4(),  # Should be excluded
            'created_at': datetime.utcnow()  # Should be excluded
        }
        
        model.update_from_dict(update_data)
        
        assert model.name == "Updated"
        assert model.description == "Updated description"
        # ID and created_at should not be updated
        assert model.id != update_data['id']
    
    def test_get_active_query(self, in_memory_db):
        """Test get_active_query class method"""
        # Create active and inactive models
        active_model = TestModel(name="Active")
        inactive_model = TestModel(name="Inactive")
        
        in_memory_db.add_all([active_model, inactive_model])
        in_memory_db.commit()
        
        # Soft delete one model
        inactive_model.soft_delete()
        in_memory_db.commit()
        
        # Query active records
        active_query = TestModel.get_active_query(in_memory_db)
        active_records = active_query.all()
        
        assert len(active_records) == 1
        assert active_records[0].name == "Active"
    
    def test_get_by_id_method(self, in_memory_db):
        """Test get_by_id class method"""
        model = TestModel(name="Test")
        in_memory_db.add(model)
        in_memory_db.commit()
        
        # Test finding active record
        found_model = TestModel.get_by_id(in_memory_db, model.id)
        assert found_model is not None
        assert found_model.id == model.id
        
        # Test with non-existent ID
        non_existent = TestModel.get_by_id(in_memory_db, uuid.uuid4())
        assert non_existent is None
    
    def test_get_by_id_with_inactive(self, in_memory_db):
        """Test get_by_id with inactive records"""
        model = TestModel(name="Test")
        in_memory_db.add(model)
        in_memory_db.commit()
        
        # Soft delete the model
        model.soft_delete()
        in_memory_db.commit()
        
        # Should not find inactive record by default
        found_model = TestModel.get_by_id(in_memory_db, model.id)
        assert found_model is None
        
        # Should find inactive record when explicitly requested
        found_inactive = TestModel.get_by_id(in_memory_db, model.id, include_inactive=True)
        assert found_inactive is not None
        assert found_inactive.id == model.id
    
    def test_save_method(self, in_memory_db):
        """Test save method"""
        user_id = uuid.uuid4()
        model = TestModel(name="Test")
        
        saved_model = model.save(in_memory_db, user_id)
        
        assert saved_model is model
        assert model.created_by == user_id
        assert model.updated_by == user_id
    
    def test_delete_method_soft(self, in_memory_db):
        """Test soft delete via delete method"""
        user_id = uuid.uuid4()
        model = TestModel(name="Test")
        in_memory_db.add(model)
        in_memory_db.commit()
        
        model.delete(in_memory_db, user_id, hard_delete=False)
        
        assert model.is_active is False
        assert model.deleted_by == user_id
    
    def test_delete_method_hard(self, in_memory_db):
        """Test hard delete via delete method"""
        model = TestModel(name="Test")
        in_memory_db.add(model)
        in_memory_db.commit()
        model_id = model.id
        
        model.delete(in_memory_db, hard_delete=True)
        in_memory_db.commit()
        
        # Model should be completely removed
        found_model = in_memory_db.query(TestModel).filter(TestModel.id == model_id).first()
        assert found_model is None


class TestMetadataMixin:
    """Test MetadataMixin functionality"""
    
    def test_metadata_fields_exist(self):
        """Test that metadata fields are added to model"""
        model = TestModelWithMetadata(name="Test")
        
        assert hasattr(model, 'metadata_json')
        assert hasattr(model, 'notes')
        assert hasattr(model, 'tags')
    
    def test_metadata_fields_can_be_set(self, in_memory_db):
        """Test that metadata fields can be set"""
        model = TestModelWithMetadata(
            name="Test",
            metadata_json='{"key": "value"}',
            notes="Test notes",
            tags="tag1,tag2,tag3"
        )
        in_memory_db.add(model)
        in_memory_db.commit()
        
        assert model.metadata_json == '{"key": "value"}'
        assert model.notes == "Test notes"
        assert model.tags == "tag1,tag2,tag3"


class TestActiveRecordQuery:
    """Test ActiveRecordQuery functionality"""
    
    def test_active_only_filter(self, in_memory_db):
        """Test active_only query filter"""
        # Create active and inactive models
        active_model = TestModel(name="Active")
        inactive_model = TestModel(name="Inactive")
        
        in_memory_db.add_all([active_model, inactive_model])
        in_memory_db.commit()
        
        # Soft delete one model
        inactive_model.soft_delete()
        in_memory_db.commit()
        
        # Test active_only filter
        base_query = in_memory_db.query(TestModel)
        active_query = ActiveRecordQuery.active_only(base_query)
        active_records = active_query.all()
        
        assert len(active_records) == 1
        assert active_records[0].name == "Active"
    
    def test_created_between_filter(self, in_memory_db):
        """Test created_between query filter"""
        now = datetime.utcnow()
        past = now - timedelta(days=1)
        future = now + timedelta(days=1)
        
        model = TestModel(name="Test")
        in_memory_db.add(model)
        in_memory_db.commit()
        
        # Test date range filter
        base_query = in_memory_db.query(TestModel)
        filtered_query = ActiveRecordQuery.created_between(base_query, past, future)
        results = filtered_query.all()
        
        assert len(results) == 1
        assert results[0].name == "Test"
    
    def test_updated_since_filter(self, in_memory_db):
        """Test updated_since query filter"""
        past = datetime.utcnow() - timedelta(hours=1)
        
        model = TestModel(name="Test")
        in_memory_db.add(model)
        in_memory_db.commit()
        
        # Test updated since filter
        base_query = in_memory_db.query(TestModel)
        filtered_query = ActiveRecordQuery.updated_since(base_query, past)
        results = filtered_query.all()
        
        assert len(results) == 1
        assert results[0].name == "Test"
    
    def test_created_by_user_filter(self, in_memory_db):
        """Test created_by_user query filter"""
        user_id = uuid.uuid4()
        other_user_id = uuid.uuid4()
        
        model1 = TestModel(name="Test1", created_by=user_id)
        model2 = TestModel(name="Test2", created_by=other_user_id)
        
        in_memory_db.add_all([model1, model2])
        in_memory_db.commit()
        
        # Test created by user filter
        base_query = in_memory_db.query(TestModel)
        filtered_query = ActiveRecordQuery.created_by_user(base_query, user_id)
        results = filtered_query.all()
        
        assert len(results) == 1
        assert results[0].name == "Test1"
        assert results[0].created_by == user_id