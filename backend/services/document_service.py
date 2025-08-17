"""
Document management service for the Export Software Suite

Handles document metadata, versioning, approvals, and file operations.
"""
from datetime import datetime
import hashlib
import os
from typing import IO, Dict, List, Optional, Tuple, Union
import uuid

from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from backend.models.document import (
    Document, DocumentType, DocumentStatusEnum, AccessLevelEnum
)
from backend.models.order import OrderDocument
from backend.schemas.document import (
    DocumentCreate, DocumentUpdate, DocumentTypeCreate, DocumentTypeUpdate
)
from config.settings import settings


# Local exceptions mirroring the pattern used in other services
class ValidationError(Exception):
    """Validation error for document operations"""
    pass


class NotFoundError(Exception):
    """Resource not found error"""
    pass


class BusinessRuleError(Exception):
    """Violation of business rules"""
    pass

class DocumentService:
    """
    Service class for document-related operations.
    """

    @staticmethod
    def _get_storage_path(file_name: str) -> str:
        """Generate a unique storage path for a file."""
        # Use a subdirectory structure to avoid too many files in one folder
        # e.g., /base_path/ab/cd/abcdef12345.pdf
        file_ext = os.path.splitext(file_name)[1]
        unique_name = f"{uuid.uuid4()}{file_ext}"
        base_path = settings.upload_dir
        return os.path.join(base_path, unique_name[:2], unique_name[2:4], unique_name)

    @staticmethod
    def _calculate_hash(file_stream: IO) -> str:
        """Calculate SHA-256 hash of a file stream."""
        hash_sha256 = hashlib.sha256()
        for chunk in iter(lambda: file_stream.read(4096), b""):
            hash_sha256.update(chunk)
        file_stream.seek(0) # Reset stream position
        return hash_sha256.hexdigest()

    @staticmethod
    def upload_document(
        db: Session, 
        file_stream: IO, 
        file_name: str, 
        mime_type: str, 
        doc_data: Union[DocumentCreate, Dict]
    ) -> Document:
        """
        Upload a new document, save the file, and create the database record.
        """
        if isinstance(doc_data, dict):
            doc_data = DocumentCreate(**doc_data)

        # Get document type for validation
        doc_type = db.query(DocumentType).filter(DocumentType.id == doc_data.document_type_id).first()
        if not doc_type:
            raise NotFoundError(f"DocumentType with ID {doc_data.document_type_id} not found")

        # Validate file type and size
        file_ext = os.path.splitext(file_name)[1].lstrip('.').lower()
        if not doc_type.is_file_type_allowed(file_ext):
            raise ValidationError(f"File type '{file_ext}' not allowed for this document type")
        
        file_stream.seek(0, os.SEEK_END)
        file_size = file_stream.tell()
        file_stream.seek(0)
        if doc_type.max_file_size and file_size > doc_type.max_file_size:
            raise ValidationError(f"File size {file_size} exceeds limit of {doc_type.max_file_size} bytes")

        # Save file to storage
        storage_path = DocumentService._get_storage_path(file_name)
        os.makedirs(os.path.dirname(storage_path), exist_ok=True)
        with open(storage_path, 'wb') as f:
            f.write(file_stream.read())
        file_stream.seek(0)

        # Create document record
        file_hash = DocumentService._calculate_hash(file_stream)
        
        document = Document(
            **doc_data.dict(),
            file_name=file_name,
            file_path=storage_path,
            file_size=file_size,
            mime_type=mime_type,
            file_hash=file_hash,
            is_latest_version=True
        )

        db.add(document)
        db.commit()
        db.refresh(document)
        return document

    # Document Type Methods used by router
    @staticmethod
    def create_document_type(db: Session, type_in: Union[DocumentTypeCreate, Dict]) -> DocumentType:
        """Create a new document type with basic uniqueness checks."""
        if isinstance(type_in, dict):
            type_in = DocumentTypeCreate(**type_in)

        # Ensure code uniqueness
        existing = db.query(DocumentType).filter(DocumentType.code == type_in.code).first()
        if existing:
            raise BusinessRuleError(f"DocumentType code '{type_in.code}' already exists")

        doc_type = DocumentType(**type_in.dict())
        db.add(doc_type)
        db.commit()
        db.refresh(doc_type)
        return doc_type

    @staticmethod
    def get_all_document_types(db: Session) -> List[DocumentType]:
        """Return all document types ordered by name."""
        return db.query(DocumentType).order_by(DocumentType.name.asc()).all()

    @staticmethod
    def create_new_version(
        db: Session, 
        previous_doc_id: uuid.UUID, 
        file_stream: IO, 
        file_name: str, 
        mime_type: str, 
        update_data: Dict
    ) -> Document:
        """
        Create a new version of an existing document.
        """
        previous_doc = db.query(Document).filter(Document.id == previous_doc_id).first()
        if not previous_doc:
            raise NotFoundError(f"Document with ID {previous_doc_id} not found")

        # Create new document record from old one
        new_doc_data = DocumentCreate.from_orm(previous_doc).dict()
        new_doc_data.update(update_data)
        
        # Upload new file and create document
        new_document = DocumentService.upload_document(db, file_stream, file_name, mime_type, new_doc_data)

        # Link versions
        new_document.previous_version_id = previous_doc.id
        previous_doc.is_latest_version = False
        
        # Update version number (simple increment)
        try:
            major, minor = map(int, previous_doc.version.split('.'))
            new_document.version = f"{major}.{minor + 1}"
        except ValueError:
            new_document.version = f"{previous_doc.version}-new"

        db.commit()
        db.refresh(new_document)
        return new_document

    @staticmethod
    def get_document_by_id(db: Session, doc_id: uuid.UUID) -> Optional[Document]:
        """
        Retrieve a document by its ID.
        """
        return db.query(Document).options(joinedload(Document.document_type)).filter(Document.id == doc_id).first()

    @staticmethod
    def update_document_metadata(db: Session, doc_id: uuid.UUID, update_data: Union[DocumentUpdate, Dict]) -> Document:
        """
        Update a document's metadata.
        """
        document = DocumentService.get_document_by_id(db, doc_id)
        if not document:
            raise NotFoundError(f"Document with ID {doc_id} not found")

        if isinstance(update_data, dict):
            update_data = DocumentUpdate(**update_data)

        for key, value in update_data.dict(exclude_unset=True).items():
            setattr(document, key, value)

        document.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(document)
        return document

    @staticmethod
    def delete_document(db: Session, doc_id: uuid.UUID) -> bool:
        """
        Delete a document record and its associated file.
        """
        document = DocumentService.get_document_by_id(db, doc_id)
        if not document:
            return False
        
        # Delete file from storage
        if os.path.exists(document.file_path):
            os.remove(document.file_path)
        
        db.delete(document)
        db.commit()
        return True

    @staticmethod
    def search_documents(
        db: Session, query: str = '', doc_type_id: Optional[uuid.UUID] = None,
        status: Optional[DocumentStatusEnum] = None, page: int = 1, page_size: int = 20
    ) -> Tuple[List[Document], int]:
        """
        Search for documents.
        """
        q = db.query(Document).filter(Document.is_latest_version == True)
        
        if query:
            search = f"%{query}%"
            q = q.filter(or_(Document.title.ilike(search), Document.description.ilike(search), Document.file_name.ilike(search)))
        
        if doc_type_id:
            q = q.filter(Document.document_type_id == doc_type_id)
        if status:
            q = q.filter(Document.status == status)
            
        total_count = q.count()
        documents = q.order_by(Document.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
        return documents, total_count

    # ... (other methods for document types, linking to orders, etc.)
