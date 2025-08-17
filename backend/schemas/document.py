"""
Pydantic schemas for document-related operations used by DocumentService.
"""
from datetime import datetime
import uuid
from typing import Optional
from pydantic import BaseModel, Field
from backend.models.document import DocumentStatusEnum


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
    file_size: Optional[int] = None
    mime_type: Optional[str] = None
    version: str
    is_latest_version: bool
    created_at: datetime

    class Config:
        from_attributes = True
