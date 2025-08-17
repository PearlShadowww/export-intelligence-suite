"""
Client-related Pydantic models for request/response validation.
"""
from typing import List, Optional
from datetime import datetime
from pydantic import BaseModel, Field, EmailStr
from uuid import UUID
from decimal import Decimal

from backend.models.client import (
    ClientStatusEnum,
    ClientTypeEnum,
    InteractionTypeEnum,
    PaymentTermsEnum,
)


# -------- Client Schemas --------
class ClientBase(BaseModel):
    client_code: str = Field(..., max_length=50, description="Unique client identification code")
    display_name: str = Field(..., max_length=200, description="Display name for the client")

    company_name: Optional[str] = Field(None, max_length=200)
    first_name: Optional[str] = Field(None, max_length=100)
    last_name: Optional[str] = Field(None, max_length=100)

    client_type: ClientTypeEnum = Field(default=ClientTypeEnum.INDIVIDUAL)
    status: ClientStatusEnum = Field(default=ClientStatusEnum.PENDING_APPROVAL)

    # Contact info
    email: Optional[EmailStr] = None
    phone: Optional[str] = Field(None, max_length=50)
    mobile: Optional[str] = Field(None, max_length=50)
    website: Optional[str] = Field(None, max_length=255)

    # Billing address
    billing_address_line1: Optional[str] = Field(None, max_length=255)
    billing_address_line2: Optional[str] = Field(None, max_length=255)
    billing_city: Optional[str] = Field(None, max_length=100)
    billing_state_province: Optional[str] = Field(None, max_length=100)
    billing_postal_code: Optional[str] = Field(None, max_length=20)
    billing_country: Optional[str] = Field(None, max_length=100)

    # Shipping address
    shipping_address_line1: Optional[str] = Field(None, max_length=255)
    shipping_address_line2: Optional[str] = Field(None, max_length=255)
    shipping_city: Optional[str] = Field(None, max_length=100)
    shipping_state_province: Optional[str] = Field(None, max_length=100)
    shipping_postal_code: Optional[str] = Field(None, max_length=20)
    shipping_country: Optional[str] = Field(None, max_length=100)

    # Business info
    tax_id: Optional[str] = Field(None, max_length=50)
    registration_number: Optional[str] = Field(None, max_length=100)
    vat_number: Optional[str] = Field(None, max_length=50)

    # Financial info
    credit_limit: Optional[Decimal] = None
    payment_terms: Optional[PaymentTermsEnum] = None
    currency: Optional[str] = Field("USD", max_length=3)

    # Notes / tags
    notes: Optional[str] = None
    tags: Optional[List[str]] = None


class ClientCreate(ClientBase):
    pass


class ClientUpdate(BaseModel):
    # All fields optional for partial update
    client_code: Optional[str] = Field(None, max_length=50)
    display_name: Optional[str] = Field(None, max_length=200)

    company_name: Optional[str] = Field(None, max_length=200)
    first_name: Optional[str] = Field(None, max_length=100)
    last_name: Optional[str] = Field(None, max_length=100)

    client_type: Optional[ClientTypeEnum] = None
    status: Optional[ClientStatusEnum] = None

    email: Optional[EmailStr] = None
    phone: Optional[str] = Field(None, max_length=50)
    mobile: Optional[str] = Field(None, max_length=50)
    website: Optional[str] = Field(None, max_length=255)

    billing_address_line1: Optional[str] = Field(None, max_length=255)
    billing_address_line2: Optional[str] = Field(None, max_length=255)
    billing_city: Optional[str] = Field(None, max_length=100)
    billing_state_province: Optional[str] = Field(None, max_length=100)
    billing_postal_code: Optional[str] = Field(None, max_length=20)
    billing_country: Optional[str] = Field(None, max_length=100)

    shipping_address_line1: Optional[str] = Field(None, max_length=255)
    shipping_address_line2: Optional[str] = Field(None, max_length=255)
    shipping_city: Optional[str] = Field(None, max_length=100)
    shipping_state_province: Optional[str] = Field(None, max_length=100)
    shipping_postal_code: Optional[str] = Field(None, max_length=20)
    shipping_country: Optional[str] = Field(None, max_length=100)

    tax_id: Optional[str] = Field(None, max_length=50)
    registration_number: Optional[str] = Field(None, max_length=100)
    vat_number: Optional[str] = Field(None, max_length=50)

    credit_limit: Optional[Decimal] = None
    payment_terms: Optional[PaymentTermsEnum] = None
    currency: Optional[str] = Field(None, max_length=3)

    notes: Optional[str] = None
    tags: Optional[List[str]] = None


# -------- Client Contact Schemas --------
class ClientContactBase(BaseModel):
    first_name: str = Field(..., max_length=100)
    last_name: str = Field(..., max_length=100)
    title: Optional[str] = Field(None, max_length=100)
    department: Optional[str] = Field(None, max_length=100)
    email: Optional[EmailStr] = None
    phone: Optional[str] = Field(None, max_length=50)
    mobile: Optional[str] = Field(None, max_length=50)
    is_primary: Optional[bool] = False
    is_decision_maker: Optional[bool] = False


class ClientContactCreate(ClientContactBase):
    pass


class ClientContactUpdate(BaseModel):
    first_name: Optional[str] = Field(None, max_length=100)
    last_name: Optional[str] = Field(None, max_length=100)
    title: Optional[str] = Field(None, max_length=100)
    department: Optional[str] = Field(None, max_length=100)
    email: Optional[EmailStr] = None
    phone: Optional[str] = Field(None, max_length=50)
    mobile: Optional[str] = Field(None, max_length=50)
    is_primary: Optional[bool] = None
    is_decision_maker: Optional[bool] = None


__all__ = [
    "ClientCreate",
    "ClientUpdate",
    "ClientContactCreate",
    "ClientContactUpdate",
    "ClientStatusEnum",
    "ClientTypeEnum",
    "InteractionTypeEnum",
    "PaymentTermsEnum",
]
