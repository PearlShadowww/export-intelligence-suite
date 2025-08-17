"""
API route handlers for the Export Software Suite
"""

from .auth import router as auth_router
from .orders import router as orders_router
from .vendors import router as vendors_router
from .clients import router as clients_router
from .documents import router as documents_router
from .dashboard import router as dashboard_router

__all__ = [
    "auth_router",
    "orders_router",
    "vendors_router",
    "clients_router",
    "documents_router",
    "dashboard_router"
]