"""
API endpoints for managing documents and document types.
"""

import uuid
from typing import List, Optional

from fastapi import (
    APIRouter, Depends, HTTPException, Query, status, UploadFile, File
)
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from config.database import get_db
from backend.models.document import DocumentStatusEnum
from backend.services.document_service import DocumentService, NotFoundError, ValidationError, BusinessRuleError
from backend.routers.auth import get_current_active_user
from pydantic import BaseModel, Field

router = APIRouter(
    prefix="/documents",
    tags=["Documents"],
    dependencies=[Depends(get_current_active_user)],
)

# Pydantic Schemas

class DocumentTypeBase(BaseModel):
    name: str = Field(..., max_length=100)
    code: str = Field(..., max_length=20)
    description: Optional[str] = None
    category: Optional[str] = Field(None, max_length=50)
    allowed_file_types: Optional[str] = Field(None, max_length=200)
    max_file_size: Optional[int] = Field(None, ge=0)
    requires_approval: bool = False
    has_expiry: bool = False

class DocumentTypeCreate(DocumentTypeBase):
    pass

class DocumentTypeUpdate(BaseModel):
    name: Optional[str] = Field(None, max_length=100)
    code: Optional[str] = Field(None, max_length=20)
    description: Optional[str] = None
    category: Optional[str] = Field(None, max_length=50)
    allowed_file_types: Optional[str] = Field(None, max_length=200)
    max_file_size: Optional[int] = Field(None, ge=0)
    requires_approval: Optional[bool] = None
    has_expiry: Optional[bool] = None

class DocumentTypeResponse(DocumentTypeBase):
    id: uuid.UUID

    class Config:
        from_attributes = True

class DocumentBase(BaseModel):
    title: str = Field(..., max_length=200)
    description: Optional[str] = None
    document_number: Optional[str] = Field(None, max_length=100)
    document_type_id: uuid.UUID

class DocumentCreate(DocumentBase):
    pass

class DocumentUpdate(BaseModel):
    title: Optional[str] = Field(None, max_length=200)
    description: Optional[str] = None
    document_number: Optional[str] = Field(None, max_length=100)

class DocumentResponse(DocumentBase):
    id: uuid.UUID
    status: DocumentStatusEnum
    file_name: str
    file_size: int
    mime_type: str
    version: str
    is_latest_version: bool

    class Config:
        from_attributes = True

class PaginatedDocumentResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: List[DocumentResponse]

# Document Type Endpoints
@router.post("/types", response_model=DocumentTypeResponse, status_code=status.HTTP_201_CREATED)
def create_document_type(type_in: DocumentTypeCreate, db: Session = Depends(get_db)):
    try:
        doc_type = DocumentService.create_document_type(db, type_in)
        return doc_type
    except BusinessRuleError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))

@router.get("/types", response_model=List[DocumentTypeResponse])
def get_document_types(db: Session = Depends(get_db)):
    return DocumentService.get_all_document_types(db)

# Document Endpoints
@router.post("/upload", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
def upload_document(
    title: str = Query(...),
    document_type_id: uuid.UUID = Query(...),
    description: Optional[str] = Query(None),
    document_number: Optional[str] = Query(None),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    doc_data = DocumentCreate(title=title, description=description, document_number=document_number, document_type_id=document_type_id)
    try:
        document = DocumentService.upload_document(
            db, file_stream=file.file, file_name=file.filename, mime_type=file.content_type, doc_data=doc_data
        )
        return document
    except (NotFoundError, ValidationError, BusinessRuleError) as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.get("/", response_model=PaginatedDocumentResponse)
def search_documents(
    db: Session = Depends(get_db),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: Optional[str] = None,
    status: Optional[DocumentStatusEnum] = None,
    doc_type_id: Optional[uuid.UUID] = None,
):
    docs, total = DocumentService.search_documents(
        db, query=search, status=status, doc_type_id=doc_type_id, page=page, page_size=page_size
    )
    return PaginatedDocumentResponse(total=total, page=page, page_size=page_size, items=docs)

@router.get("/{doc_id}/download")
def download_document(doc_id: uuid.UUID, db: Session = Depends(get_db)):
    doc = DocumentService.get_document_by_id(db, doc_id)
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    return FileResponse(doc.file_path, media_type=doc.mime_type, filename=doc.file_name)

@router.put("/{doc_id}", response_model=DocumentResponse)
def update_document_metadata(doc_id: uuid.UUID, doc_in: DocumentUpdate, db: Session = Depends(get_db)):
    try:
        document = DocumentService.update_document_metadata(db, doc_id, doc_in)
        return document
    except NotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

@router.delete("/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(doc_id: uuid.UUID, db: Session = Depends(get_db)):
    if not DocumentService.delete_document(db, doc_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
