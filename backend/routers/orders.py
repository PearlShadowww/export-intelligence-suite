"""
Order management API endpoints.
"""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import List, Optional, Dict, Any

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field

from config.database import get_db
from backend.models import User
from backend.models.order import OrderStatusEnum, OrderPriorityEnum
from backend.services.order_service import OrderService, OrderValidationError, OrderBusinessRuleError
from backend.routers.auth import get_current_active_user

router = APIRouter(
    prefix="/orders",
    tags=["orders"],
    dependencies=[Depends(get_current_active_user)]
)

# Pydantic Schemas for Order Items

class OrderItemBase(BaseModel):
    product_id: uuid.UUID
    quantity: int = Field(..., gt=0)
    unit_price: Decimal = Field(..., gt=0)
    specifications: Optional[str] = None

class OrderItemCreate(OrderItemBase):
    pass

class OrderItemUpdate(BaseModel):
    quantity: Optional[int] = Field(None, gt=0)
    unit_price: Optional[Decimal] = Field(None, gt=0)
    specifications: Optional[str] = None

class OrderItemResponse(OrderItemBase):
    id: uuid.UUID
    subtotal: Decimal

    class Config:
        from_attributes = True

# Pydantic Schemas for Orders

class OrderBase(BaseModel):
    title: str = Field(..., min_length=3, max_length=200)
    description: Optional[str] = None
    priority: OrderPriorityEnum = OrderPriorityEnum.NORMAL
    currency: str = Field('USD', min_length=3, max_length=3)
    expected_delivery_date: Optional[datetime] = None

class OrderCreate(OrderBase):
    client_id: uuid.UUID

class OrderUpdate(OrderBase):
    client_id: Optional[uuid.UUID] = None
    title: Optional[str] = Field(None, min_length=3, max_length=200)
    priority: Optional[OrderPriorityEnum] = None
    currency: Optional[str] = Field(None, min_length=3, max_length=3)

class OrderResponse(OrderBase):
    id: uuid.UUID
    order_number: str
    client_id: uuid.UUID
    status: OrderStatusEnum
    total_amount: Decimal
    order_date: datetime
    actual_delivery_date: Optional[datetime] = None
    order_items: List[OrderItemResponse] = []

    class Config:
        from_attributes = True

class OrderStatusUpdate(BaseModel):
    status: OrderStatusEnum
    reason: Optional[str] = None
    notes: Optional[str] = None

class PaginatedOrderResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: List[OrderResponse]


@router.get("/", response_model=PaginatedOrderResponse)
def get_orders(
    db: Session = Depends(get_db),
    skip: int = Query(0, ge=0, alias="page"),
    limit: int = Query(10, ge=1, le=100, alias="pageSize"),
    sort_by: str = Query("created_at", alias="sortBy"),
    sort_order: str = Query("desc", alias="sortOrder"),
    client_id: Optional[uuid.UUID] = Query(None, alias="clientId"),
    status: Optional[OrderStatusEnum] = None,
    priority: Optional[OrderPriorityEnum] = None,
    start_date: Optional[datetime] = Query(None, alias="startDate"),
    end_date: Optional[datetime] = Query(None, alias="endDate"),
    search: Optional[str] = None
):
    """
    Retrieve a paginated list of orders with filtering and sorting.
    """
    filters = {
        "client_id": client_id,
        "status": status,
        "priority": priority,
        "start_date": start_date,
        "end_date": end_date,
        "search": search
    }
    
    page_number = skip
    skip_records = page_number * limit

    orders, total_count = OrderService.get_orders(
        db=db,
        skip=skip_records,
        limit=limit,
        sort_by=sort_by,
        sort_order=sort_order,
        filters={k: v for k, v in filters.items() if v is not None}
    )
    
    return PaginatedOrderResponse(
        total=total_count,
        page=page_number,
        page_size=limit,
        items=orders
    )


@router.post("/", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
def create_order(
    order_in: OrderCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    Create a new order.
    """
    try:
        order = OrderService.create_order(
            db=db,
            client_id=order_in.client_id,
            title=order_in.title,
            description=order_in.description,
            priority=order_in.priority,
            expected_delivery_date=order_in.expected_delivery_date,
            currency=order_in.currency,
            created_by=current_user.id
        )
        return order
    except OrderValidationError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/{order_id}", response_model=OrderResponse)
def get_order(
    order_id: uuid.UUID,
    db: Session = Depends(get_db)
):
    """
    Retrieve a single order by its ID.
    """
    order = OrderService.get_order_by_id(db, order_id)
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    return order


@router.put("/{order_id}", response_model=OrderResponse)
def update_order(
    order_id: uuid.UUID,
    order_in: OrderUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    Update an existing order.
    """
    try:
        updated_order = OrderService.update_order(
            db=db,
            order_id=order_id,
            update_data=order_in.dict(exclude_unset=True),
            updated_by=current_user.id
        )
        return updated_order
    except OrderValidationError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except OrderBusinessRuleError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.patch("/{order_id}/status", response_model=OrderResponse)
def update_order_status(
    order_id: uuid.UUID,
    status_in: OrderStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    Update the status of an order.
    """
    try:
        order = OrderService.update_order_status(
            db=db,
            order_id=order_id,
            new_status=status_in.status,
            reason=status_in.reason,
            notes=status_in.notes,
            updated_by=current_user.id
        )
        return order
    except (OrderValidationError, OrderBusinessRuleError) as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.post("/{order_id}/items", response_model=OrderItemResponse, status_code=status.HTTP_201_CREATED)
def add_order_item(
    order_id: uuid.UUID,
    item_in: OrderItemCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    Add an item to an order.
    """
    try:
        item = OrderService.add_order_item(
            db=db,
            order_id=order_id,
            product_id=item_in.product_id,
            quantity=item_in.quantity,
            unit_price=item_in.unit_price,
            specifications=item_in.specifications,
            created_by=current_user.id
        )
        return item
    except (OrderValidationError, OrderBusinessRuleError) as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.put("/items/{item_id}", response_model=OrderItemResponse)
def update_order_item(
    item_id: uuid.UUID,
    item_in: OrderItemUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    Update an item in an order.
    """
    try:
        item = OrderService.update_order_item(
            db=db,
            item_id=item_id,
            update_data=item_in.dict(exclude_unset=True),
            updated_by=current_user.id
        )
        return item
    except (OrderValidationError, OrderBusinessRuleError) as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.delete("/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_order_item(
    item_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    Remove an item from an order.
    """
    try:
        if not OrderService.remove_order_item(db, item_id, current_user.id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order item not found")
    except (OrderValidationError, OrderBusinessRuleError) as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
