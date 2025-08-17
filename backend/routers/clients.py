"""
API endpoints for managing clients, client contacts, and client history.
"""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from config.database import get_db
from backend.models.user import User
from backend.models.client import (
    ClientStatusEnum,
    ClientTypeEnum,
    InteractionTypeEnum,
    PaymentTermsEnum,
)
from backend.services.client_service import ClientService, NotFoundError, ValidationError, BusinessRuleError
from backend.routers.auth import get_current_active_user
from pydantic import BaseModel, Field

router = APIRouter(
    prefix="/clients",
    tags=["Clients"],
    dependencies=[Depends(get_current_active_user)],
)

# Pydantic Schemas

class AddressSchema(BaseModel):
    line1: Optional[str] = None
    line2: Optional[str] = None
    city: Optional[str] = None
    state_province: Optional[str] = None
    postal_code: Optional[str] = None
    country: Optional[str] = None

class ClientBase(BaseModel):
    client_code: str = Field(..., min_length=1, max_length=50)
    company_name: Optional[str] = Field(None, max_length=200)
    first_name: Optional[str] = Field(None, max_length=100)
    last_name: Optional[str] = Field(None, max_length=100)
    display_name: str = Field(..., min_length=1, max_length=200)
    client_type: ClientTypeEnum = ClientTypeEnum.INDIVIDUAL
    email: Optional[str] = None
    phone: Optional[str] = None
    mobile: Optional[str] = None
    website: Optional[str] = None
    billing_address: Optional[AddressSchema] = None
    shipping_address: Optional[AddressSchema] = None
    tax_id: Optional[str] = None
    registration_number: Optional[str] = None
    credit_limit: Optional[Decimal] = Field(None, ge=0)
    payment_terms: PaymentTermsEnum = PaymentTermsEnum.NET_30

class ClientCreate(ClientBase):
    pass

class ClientUpdate(BaseModel):
    company_name: Optional[str] = Field(None, max_length=200)
    first_name: Optional[str] = Field(None, max_length=100)
    last_name: Optional[str] = Field(None, max_length=100)
    display_name: Optional[str] = Field(None, min_length=1, max_length=200)
    client_type: Optional[ClientTypeEnum] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    mobile: Optional[str] = None
    website: Optional[str] = None
    billing_address: Optional[AddressSchema] = None
    shipping_address: Optional[AddressSchema] = None
    tax_id: Optional[str] = None
    registration_number: Optional[str] = None
    credit_limit: Optional[Decimal] = Field(None, ge=0)
    payment_terms: Optional[PaymentTermsEnum] = None

class ClientContactBase(BaseModel):
    first_name: str
    last_name: str
    title: Optional[str] = None
    department: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    mobile: Optional[str] = None
    is_primary: bool = False
    is_decision_maker: bool = False

class ClientContactCreate(ClientContactBase):
    pass

class ClientContactUpdate(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    title: Optional[str] = None
    department: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    mobile: Optional[str] = None
    is_primary: Optional[bool] = None
    is_decision_maker: Optional[bool] = None

class ClientContactResponse(ClientContactBase):
    id: uuid.UUID
    client_id: uuid.UUID

    class Config:
        from_attributes = True

class ClientHistoryBase(BaseModel):
    interaction_type: InteractionTypeEnum
    subject: str
    description: Optional[str] = None
    interaction_date: datetime = Field(default_factory=datetime.utcnow)
    duration_minutes: Optional[int] = None
    follow_up_required: bool = False
    follow_up_date: Optional[datetime] = None
    follow_up_notes: Optional[str] = None
    outcome: Optional[str] = None

class ClientHistoryCreate(ClientHistoryBase):
    pass

class ClientHistoryResponse(ClientHistoryBase):
    id: uuid.UUID
    client_id: uuid.UUID
    created_by: Optional[uuid.UUID] = None

    class Config:
        from_attributes = True

class ClientResponse(ClientBase):
    id: uuid.UUID
    status: ClientStatusEnum
    total_orders: int
    total_value: Decimal
    average_order_value: Decimal
    first_order_date: Optional[datetime] = None
    last_order_date: Optional[datetime] = None
    contacts: List[ClientContactResponse] = []
    history: List[ClientHistoryResponse] = []

    class Config:
        from_attributes = True

class PaginatedClientResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: List[ClientResponse]

class ClientStatusUpdate(BaseModel):
    status: ClientStatusEnum

# Client Endpoints
@router.post("/", response_model=ClientResponse, status_code=status.HTTP_201_CREATED)
def create_client(client_in: ClientCreate, db: Session = Depends(get_db)):
    try:
        client = ClientService.create_client(db, client_in)
        return client
    except (ValidationError, BusinessRuleError) as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.get("/", response_model=PaginatedClientResponse)
def get_clients(
    db: Session = Depends(get_db),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: Optional[str] = None,
    status: Optional[ClientStatusEnum] = None,
    client_type: Optional[ClientTypeEnum] = None,
    country: Optional[str] = None,
    sort_by: str = Query("display_name"),
    sort_order: str = Query("asc"),
):
    clients, total = ClientService.search_clients(
        db, query=search, status=status, client_type=client_type, country=country,
        page=page, page_size=page_size, sort_by=sort_by, sort_order=sort_order
    )
    return PaginatedClientResponse(total=total, page=page, page_size=page_size, items=clients)

@router.get("/{client_id}", response_model=ClientResponse)
def get_client(client_id: uuid.UUID, db: Session = Depends(get_db)):
    client = ClientService.get_client_by_id(db, client_id)
    if not client:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Client not found")
    return client

@router.put("/{client_id}", response_model=ClientResponse)
def update_client(client_id: uuid.UUID, client_in: ClientUpdate, db: Session = Depends(get_db)):
    try:
        client = ClientService.update_client(db, client_id, client_in)
        return client
    except NotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except ValidationError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.patch("/{client_id}/status", response_model=ClientResponse)
def update_client_status(client_id: uuid.UUID, status_in: ClientStatusUpdate, db: Session = Depends(get_db)):
    try:
        client = ClientService.set_client_status(db, client_id, status_in.status)
        return client
    except NotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

# Client Contact Endpoints
@router.post("/{client_id}/contacts", response_model=ClientContactResponse, status_code=status.HTTP_201_CREATED)
def add_client_contact(client_id: uuid.UUID, contact_in: ClientContactCreate, db: Session = Depends(get_db)):
    try:
        contact = ClientService.add_contact(db, client_id, contact_in)
        return contact
    except NotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

@router.put("/contacts/{contact_id}", response_model=ClientContactResponse)
def update_client_contact(contact_id: uuid.UUID, contact_in: ClientContactUpdate, db: Session = Depends(get_db)):
    try:
        contact = ClientService.update_contact(db, contact_id, contact_in)
        return contact
    except NotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

@router.delete("/contacts/{contact_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_client_contact(contact_id: uuid.UUID, db: Session = Depends(get_db)):
    if not ClientService.remove_contact(db, contact_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contact not found")

# Client History Endpoints
@router.post("/{client_id}/history", response_model=ClientHistoryResponse, status_code=status.HTTP_201_CREATED)
def add_client_history(
    client_id: uuid.UUID,
    history_in: ClientHistoryCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    try:
        history = ClientService.add_history_entry(
            db, client_id, history_in.interaction_type, history_in.subject, user_id=current_user.id, **history_in.dict(exclude={"interaction_type", "subject"})
        )
        return history
    except NotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

@router.get("/{client_id}/history", response_model=List[ClientHistoryResponse])
def get_client_history(client_id: uuid.UUID, db: Session = Depends(get_db)):
    return ClientService.get_client_history(db, client_id)
