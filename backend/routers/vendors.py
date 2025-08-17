"""
API endpoints for managing vendors, vendor contacts, and vendor products.
"""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from config.database import get_db
from backend.models.user import User
from backend.models.vendor import (
    ContactTypeEnum,
    VendorStatusEnum,
    VendorTypeEnum,
)
from backend.services.vendor_service import (
    VendorService,
    VendorValidationError,
    VendorBusinessRuleError,
)
from backend.routers.auth import get_current_active_user
from pydantic import BaseModel, Field

router = APIRouter(
    prefix="/vendors",
    tags=["Vendors"],
    dependencies=[Depends(get_current_active_user)],
)

# Pydantic Schemas

class AddressSchema(BaseModel):
    address_line1: Optional[str] = None
    address_line2: Optional[str] = None
    city: Optional[str] = None
    state_province: Optional[str] = None
    postal_code: Optional[str] = None
    country: Optional[str] = None

class VendorBase(BaseModel):
    company_name: str = Field(..., min_length=2, max_length=200)
    vendor_code: str = Field(..., min_length=1, max_length=50)
    display_name: Optional[str] = None
    vendor_type: VendorTypeEnum = VendorTypeEnum.SUPPLIER
    email: Optional[str] = None
    phone: Optional[str] = None
    website: Optional[str] = None
    address: Optional[AddressSchema] = None
    tax_id: Optional[str] = None
    registration_number: Optional[str] = None

class VendorCreate(VendorBase):
    pass

class VendorUpdate(BaseModel):
    company_name: Optional[str] = Field(None, min_length=2, max_length=200)
    display_name: Optional[str] = None
    vendor_type: Optional[VendorTypeEnum] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    website: Optional[str] = None
    address: Optional[AddressSchema] = None
    tax_id: Optional[str] = None
    registration_number: Optional[str] = None
    rating: Optional[Decimal] = Field(None, ge=0, le=5)

class VendorContactBase(BaseModel):
    first_name: str
    last_name: str
    title: Optional[str] = None
    contact_type: ContactTypeEnum = ContactTypeEnum.PRIMARY
    email: Optional[str] = None
    phone: Optional[str] = None
    mobile: Optional[str] = None
    is_primary: bool = False

class VendorContactCreate(VendorContactBase):
    pass

class VendorContactUpdate(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    title: Optional[str] = None
    contact_type: Optional[ContactTypeEnum] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    mobile: Optional[str] = None
    is_primary: Optional[bool] = None

class VendorContactResponse(VendorContactBase):
    id: uuid.UUID
    vendor_id: uuid.UUID

    class Config:
        from_attributes = True

class VendorProductBase(BaseModel):
    product_id: uuid.UUID
    unit_price: Decimal = Field(..., ge=0)
    currency: str = Field("USD", min_length=3, max_length=3)
    minimum_order_quantity: int = Field(1, ge=1)
    is_available: bool = True
    lead_time_days: Optional[int] = Field(None, ge=0)
    stock_quantity: Optional[int] = Field(None, ge=0)
    vendor_product_code: Optional[str] = None
    vendor_product_name: Optional[str] = None

class VendorProductCreate(VendorProductBase):
    pass

class VendorProductUpdate(BaseModel):
    unit_price: Optional[Decimal] = Field(None, ge=0)
    currency: Optional[str] = Field(None, min_length=3, max_length=3)
    minimum_order_quantity: Optional[int] = Field(None, ge=1)
    is_available: Optional[bool] = None
    lead_time_days: Optional[int] = Field(None, ge=0)
    stock_quantity: Optional[int] = Field(None, ge=0)
    vendor_product_code: Optional[str] = None
    vendor_product_name: Optional[str] = None

class VendorProductResponse(VendorProductBase):
    id: uuid.UUID
    vendor_id: uuid.UUID
    price_effective_date: datetime
    last_updated_date: datetime

    class Config:
        from_attributes = True

class VendorResponse(VendorBase):
    id: uuid.UUID
    status: VendorStatusEnum
    rating: Optional[Decimal] = None
    total_orders: int
    total_value: Decimal
    established_date: Optional[datetime] = None
    last_order_date: Optional[datetime] = None
    contacts: List[VendorContactResponse] = []
    products: List[VendorProductResponse] = []

    class Config:
        from_attributes = True

class PaginatedVendorResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: List[VendorResponse]

class VendorStatusUpdate(BaseModel):
    status: VendorStatusEnum

# Vendor Endpoints

@router.post("/", response_model=VendorResponse, status_code=status.HTTP_201_CREATED)
def create_vendor(
    vendor_in: VendorCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    try:
        vendor = VendorService.create_vendor(
            db=db,
            created_by=current_user.id,
            **vendor_in.model_dump()
        )
        return vendor
    except VendorValidationError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.get("/", response_model=PaginatedVendorResponse)
def get_vendors(
    db: Session = Depends(get_db),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    query_text: Optional[str] = Query(None, alias="search"),
    status: Optional[VendorStatusEnum] = None,
    vendor_type: Optional[VendorTypeEnum] = None,
    country: Optional[str] = None,
    min_rating: Optional[Decimal] = Query(None, ge=0, le=5),
    sort_by: str = Query("company_name"),
    sort_dir: str = Query("asc"),
):
    vendors, total = VendorService.search_vendors(
        db, query_text, status, vendor_type, country, min_rating, sort_by, sort_dir, page, limit
    )
    return PaginatedVendorResponse(
        total=total,
        page=page,
        page_size=limit,
        items=vendors
    )

@router.get("/{vendor_id}", response_model=VendorResponse)
def get_vendor(vendor_id: uuid.UUID, db: Session = Depends(get_db)):
    vendor = VendorService.get_vendor_by_id(db, vendor_id)
    if not vendor:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vendor not found")
    return vendor

@router.put("/{vendor_id}", response_model=VendorResponse)
def update_vendor(
    vendor_id: uuid.UUID,
    vendor_in: VendorUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    try:
        vendor = VendorService.update_vendor(
            db, vendor_id, vendor_in.model_dump(exclude_unset=True), current_user.id
        )
        return vendor
    except VendorValidationError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

@router.patch("/{vendor_id}/status", response_model=VendorResponse)
def update_vendor_status(
    vendor_id: uuid.UUID,
    status_in: VendorStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    try:
        vendor = VendorService.set_vendor_status(db, vendor_id, status_in.status, current_user.id)
        return vendor
    except VendorValidationError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

# Vendor Contact Endpoints

@router.post("/{vendor_id}/contacts", response_model=VendorContactResponse, status_code=status.HTTP_201_CREATED)
def add_vendor_contact(
    vendor_id: uuid.UUID,
    contact_in: VendorContactCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    try:
        contact = VendorService.add_contact(
            db, vendor_id, created_by=current_user.id, **contact_in.model_dump()
        )
        return contact
    except VendorValidationError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

@router.put("/{vendor_id}/contacts/{contact_id}", response_model=VendorContactResponse)
def update_vendor_contact(
    vendor_id: uuid.UUID, # For path consistency, though not strictly needed by service
    contact_id: uuid.UUID,
    contact_in: VendorContactUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    try:
        contact = VendorService.update_contact(
            db, contact_id, contact_in.model_dump(exclude_unset=True), current_user.id
        )
        return contact
    except VendorValidationError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

@router.delete("/{vendor_id}/contacts/{contact_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_vendor_contact(
    vendor_id: uuid.UUID,
    contact_id: uuid.UUID,
    db: Session = Depends(get_db),
):
    try:
        VendorService.remove_contact(db, contact_id)
    except VendorValidationError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

# Vendor Product Endpoints

@router.post("/{vendor_id}/products", response_model=VendorProductResponse, status_code=status.HTTP_201_CREATED)
def add_vendor_product(
    vendor_id: uuid.UUID,
    product_in: VendorProductCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    try:
        product = VendorService.add_vendor_product(
            db, vendor_id, created_by=current_user.id, **product_in.model_dump()
        )
        return product
    except VendorValidationError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.get("/{vendor_id}/products", response_model=List[VendorProductResponse])
def list_vendor_products(
    vendor_id: uuid.UUID,
    db: Session = Depends(get_db),
    only_available: bool = Query(False),
):
    products, _ = VendorService.list_vendor_products(db, vendor_id, only_available=only_available)
    return products

@router.put("/{vendor_id}/products/{vendor_product_id}", response_model=VendorProductResponse)
def update_vendor_product(
    vendor_id: uuid.UUID,
    vendor_product_id: uuid.UUID,
    product_in: VendorProductUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    try:
        product = VendorService.update_vendor_product(
            db, vendor_product_id, product_in.model_dump(exclude_unset=True), current_user.id
        )
        return product
    except VendorValidationError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

@router.delete("/{vendor_id}/products/{vendor_product_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_vendor_product(
    vendor_id: uuid.UUID,
    vendor_product_id: uuid.UUID,
    db: Session = Depends(get_db),
):
    try:
        VendorService.remove_vendor_product(db, vendor_product_id)
    except VendorValidationError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
