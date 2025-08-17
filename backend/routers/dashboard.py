"""
API endpoints for the main dashboard.
"""

from typing import List, Optional
import uuid
from datetime import datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from config.database import get_db
from backend.routers.auth import get_current_active_user
from backend.services.dashboard_service import DashboardService

router = APIRouter(
    prefix="/dashboard",
    tags=["Dashboard"],
    dependencies=[Depends(get_current_active_user)],
)

# Pydantic Schemas

class ClientSummary(BaseModel):
    total: int
    active: int

class VendorSummary(BaseModel):
    total: int

class OrderSummary(BaseModel):
    total: int
    pending: int
    completed: int

class FinancialSummary(BaseModel):
    total_revenue: float

class DashboardStats(BaseModel):
    clients: ClientSummary
    vendors: VendorSummary
    orders: OrderSummary
    financials: FinancialSummary

class RecentOrder(BaseModel):
    id: uuid.UUID
    order_number: str
    title: str
    total_value: Decimal
    created_at: datetime

    class Config:
        from_attributes = True

class RecentClient(BaseModel):
    id: uuid.UUID
    display_name: str
    created_at: datetime

    class Config:
        from_attributes = True
        
class RecentDocument(BaseModel):
    id: uuid.UUID
    title: str
    file_name: str
    created_at: datetime

    class Config:
        from_attributes = True

class RecentActivity(BaseModel):
    recent_orders: List[RecentOrder]
    recent_clients: List[RecentClient]
    recent_documents: List[RecentDocument]


@router.get("/stats", response_model=DashboardStats)
def get_dashboard_stats(db: Session = Depends(get_db)):
    """
    Retrieve high-level summary statistics for the dashboard.
    """
    stats = DashboardService.get_summary_stats(db)
    return stats


@router.get("/recent-activity", response_model=RecentActivity)
def get_recent_activity(days: int = Query(7, ge=1, le=90), db: Session = Depends(get_db)):
    """
    Retrieve recent activities (new orders, clients, documents) for the dashboard.
    """
    activity = DashboardService.get_recent_activity(db, days=days)
    return activity
