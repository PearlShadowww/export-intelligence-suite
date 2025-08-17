"""
Service for aggregating data for the main dashboard.
"""

from datetime import datetime, timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.models.client import Client, ClientStatusEnum
from backend.models.document import Document
from backend.models.order import Order, OrderStatusEnum
from backend.models.vendor import Vendor


class DashboardService:
    """
    Service class for dashboard-related data aggregation.
    """

    @staticmethod
    def get_summary_stats(db: Session) -> dict:
        """
        Get high-level summary statistics for the dashboard.
        """
        total_clients = db.query(func.count(Client.id)).scalar()
        active_clients = (
            db.query(func.count(Client.id))
            .filter(Client.status == ClientStatusEnum.ACTIVE)
            .scalar()
        )

        total_vendors = db.query(func.count(Vendor.id)).scalar()

        total_orders = db.query(func.count(Order.id)).scalar()
        pending_orders = (
            db.query(func.count(Order.id))
            .filter(Order.status == OrderStatusEnum.PENDING)
            .scalar()
        )
        completed_orders = (
            db.query(func.count(Order.id))
            .filter(Order.status == OrderStatusEnum.COMPLETED)
            .scalar()
        )

        total_revenue = (
            db.query(func.sum(Order.total_amount))
            .filter(Order.status == OrderStatusEnum.COMPLETED)
            .scalar()
            or 0
        )

        return {
            "clients": {"total": total_clients, "active": active_clients},
            "vendors": {"total": total_vendors},
            "orders": {
                "total": total_orders,
                "pending": pending_orders,
                "completed": completed_orders,
            },
            "financials": {"total_revenue": float(total_revenue)},
        }

    @staticmethod
    def get_recent_activity(db: Session, days: int = 7) -> dict:
        """
        Get recent activities (new orders, new clients) in the last N days.
        """
        since_date = datetime.utcnow() - timedelta(days=days)

        recent_orders = (
            db.query(Order)
            .filter(Order.created_at >= since_date)
            .order_by(Order.created_at.desc())
            .all()
        )

        recent_clients = (
            db.query(Client)
            .filter(Client.created_at >= since_date)
            .order_by(Client.created_at.desc())
            .all()
        )
        
        recent_documents = (
            db.query(Document)
            .filter(Document.created_at >= since_date)
            .order_by(Document.created_at.desc())
            .all()
        )

        return {
            "recent_orders": recent_orders,
            "recent_clients": recent_clients,
            "recent_documents": recent_documents,
        }
