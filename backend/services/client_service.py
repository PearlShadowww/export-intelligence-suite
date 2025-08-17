"""
Client management service for the Export Software Suite

This module provides business logic for managing clients, their contacts, and related operations.
"""
from datetime import datetime
from decimal import Decimal
from typing import Dict, List, Optional, Tuple, Union
import uuid

from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from backend.models.client import (
    Client, ClientContact, ClientHistory, 
    ClientStatusEnum, ClientTypeEnum, InteractionTypeEnum, PaymentTermsEnum
)
from backend.models.order import Order, OrderStatusEnum
from backend.schemas.client import (
    ClientCreate, ClientUpdate, ClientContactCreate, ClientContactUpdate
)

# Local exceptions (keep consistent with other services' pattern)
class ValidationError(Exception):
    """Validation error for client operations"""
    pass


class NotFoundError(Exception):
    """Resource not found error"""
    pass


class BusinessRuleError(Exception):
    """Violation of business rules"""
    pass


class ClientService:
    """
    Service class for client-related operations including CRUD, contact management,
    and performance tracking.
    """

    @staticmethod
    def _validate_client_data(client_data: dict, is_update: bool = False) -> None:
        """Validate client data before create/update operations."""
        if 'client_type' in client_data and client_data['client_type']:
            try:
                ClientTypeEnum(client_data['client_type'])
            except ValueError as e:
                raise ValidationError(f"Invalid client type: {client_data['client_type']}") from e
        
        if 'status' in client_data and client_data['status']:
            try:
                ClientStatusEnum(client_data['status'])
            except ValueError as e:
                raise ValidationError(f"Invalid status: {client_data['status']}") from e
        
        if 'payment_terms' in client_data and client_data['payment_terms']:
            try:
                PaymentTermsEnum(client_data['payment_terms'])
            except ValueError as e:
                raise ValidationError(f"Invalid payment terms: {client_data['payment_terms']}") from e
        
        if not is_update:
            required_fields = ['client_code', 'display_name']
            for field in required_fields:
                if not client_data.get(field):
                    raise ValidationError(f"{field} is required")
    
    @staticmethod
    def create_client(db: Session, client_data: Union[ClientCreate, Dict]) -> Client:
        """
        Create a new client.
        """
        if isinstance(client_data, dict):
            client_data = ClientCreate(**client_data)
        
        client_dict = client_data.dict(exclude_unset=True)
        ClientService._validate_client_data(client_dict)
        
        if db.query(Client).filter(Client.client_code == client_data.client_code).first():
            raise BusinessRuleError(f"Client with code {client_data.client_code} already exists")
        
        client = Client(**client_dict)
        db.add(client)
        db.commit()
        db.refresh(client)
        return client

    @staticmethod
    def get_client_by_id(db: Session, client_id: uuid.UUID) -> Optional[Client]:
        """
        Retrieve a client by ID.
        """
        return db.query(Client).options(joinedload(Client.contacts), joinedload(Client.history)).filter(Client.id == client_id).first()

    @staticmethod
    def get_client_by_code(db: Session, client_code: str) -> Optional[Client]:
        """
        Retrieve a client by client code.
        """
        return db.query(Client).options(joinedload(Client.contacts)).filter(Client.client_code == client_code).first()

    @staticmethod
    def update_client(db: Session, client_id: uuid.UUID, update_data: Union[ClientUpdate, Dict]) -> Client:
        """
        Update an existing client.
        """
        client = ClientService.get_client_by_id(db, client_id)
        if not client:
            raise NotFoundError(f"Client with ID {client_id} not found")
        
        if isinstance(update_data, dict):
            update_data = ClientUpdate(**update_data)
        
        update_dict = update_data.dict(exclude_unset=True)
        ClientService._validate_client_data(update_dict, is_update=True)
        
        for key, value in update_dict.items():
            setattr(client, key, value)
        
        client.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(client)
        return client

    @staticmethod
    def set_client_status(db: Session, client_id: uuid.UUID, status: ClientStatusEnum) -> Client:
        """
        Set a client's status.
        """
        client = ClientService.get_client_by_id(db, client_id)
        if not client:
            raise NotFoundError(f"Client with ID {client_id} not found")
        
        client.status = status
        client.updated_at = datetime.utcnow()
        
        ClientService.add_history_entry(
            db,
            client_id=client.id,
            interaction_type=InteractionTypeEnum.SUPPORT,
            notes=f"Client status changed to {status.value}"
        )
        
        db.commit()
        db.refresh(client)
        return client

    @staticmethod
    def search_clients(
        db: Session, query: str = '', status: Optional[ClientStatusEnum] = None,
        client_type: Optional[ClientTypeEnum] = None, country: Optional[str] = None,
        min_order_value: Optional[Decimal] = None, page: int = 1, page_size: int = 20,
        sort_by: str = 'display_name', sort_order: str = 'asc'
    ) -> Tuple[List[Client], int]:
        """
        Search for clients with filtering, sorting, and pagination.
        """
        q = db.query(Client)
        
        if query:
            search = f"%{query}%"
            q = q.filter(or_(
                Client.display_name.ilike(search),
                Client.company_name.ilike(search),
                Client.email.ilike(search),
                Client.client_code.ilike(search)
            ))
        
        if status:
            q = q.filter(Client.status == status)
        if client_type:
            q = q.filter(Client.client_type == client_type)
        if country:
            q = q.filter(or_(Client.billing_country == country, Client.shipping_country == country))
        if min_order_value is not None:
            q = q.filter(Client.total_value >= min_order_value)
        
        total_count = q.count()
        
        sort_column = getattr(Client, sort_by, Client.display_name)
        if sort_order == 'desc':
            q = q.order_by(sort_column.desc())
        else:
            q = q.order_by(sort_column.asc())
            
        clients = q.offset((page - 1) * page_size).limit(page_size).all()
        return clients, total_count

    @staticmethod
    def add_contact(db: Session, client_id: uuid.UUID, contact_data: Union[ClientContactCreate, Dict]) -> ClientContact:
        """
        Add a new contact to a client.
        """
        client = ClientService.get_client_by_id(db, client_id)
        if not client:
            raise NotFoundError(f"Client with ID {client_id} not found")

        if isinstance(contact_data, dict):
            contact_data = ClientContactCreate(**contact_data)

        contact = ClientContact(**contact_data.dict(), client_id=client_id)
        db.add(contact)
        db.commit()
        db.refresh(contact)
        return contact

    @staticmethod
    def update_contact(db: Session, contact_id: uuid.UUID, update_data: Union[ClientContactUpdate, Dict]) -> ClientContact:
        """
        Update an existing client contact.
        """
        contact = db.query(ClientContact).filter(ClientContact.id == contact_id).first()
        if not contact:
            raise NotFoundError(f"Contact with ID {contact_id} not found")

        if isinstance(update_data, dict):
            update_data = ClientContactUpdate(**update_data)

        for key, value in update_data.dict(exclude_unset=True).items():
            setattr(contact, key, value)

        contact.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(contact)
        return contact

    @staticmethod
    def remove_contact(db: Session, contact_id: uuid.UUID) -> bool:
        """
        Remove a contact from a client.
        """
        contact = db.query(ClientContact).filter(ClientContact.id == contact_id).first()
        if not contact:
            return False
        
        db.delete(contact)
        db.commit()
        return True

    @staticmethod
    def add_history_entry(db: Session, client_id: uuid.UUID, interaction_type: InteractionTypeEnum, notes: str, user_id: Optional[uuid.UUID] = None) -> ClientHistory:
        """
        Add an entry to the client's interaction history.
        """
        client = ClientService.get_client_by_id(db, client_id)
        if not client:
            raise NotFoundError(f"Client with ID {client_id} not found")
        
        history_entry = ClientHistory(
            client_id=client_id,
            interaction_type=interaction_type,
            notes=notes,
            created_by_id=user_id
        )
        db.add(history_entry)
        db.commit()
        db.refresh(history_entry)
        return history_entry

    @staticmethod
    def get_client_history(db: Session, client_id: uuid.UUID) -> List[ClientHistory]:
        """
        Get all history entries for a client.
        """
        return db.query(ClientHistory).filter(ClientHistory.client_id == client_id).order_by(ClientHistory.created_at.desc()).all()

    @staticmethod
    def update_client_performance_metrics(db: Session, client_id: uuid.UUID) -> Client:
        """
        Recalculate and update performance metrics for a client based on their orders.
        """
        client = ClientService.get_client_by_id(db, client_id)
        if not client:
            raise NotFoundError(f"Client with ID {client_id} not found")

        # Get order stats
        stats = db.query(
            func.count(Order.id),
            func.sum(Order.total_value),
            func.min(Order.created_at),
            func.max(Order.created_at)
        ).filter(Order.client_id == client_id, Order.status != OrderStatusEnum.CANCELLED).first()

        order_count, total_value, first_order, last_order = stats
        
        client.total_orders = order_count or 0
        client.total_value = total_value or Decimal('0.00')
        client.first_order_date = first_order
        client.last_order_date = last_order
        
        if client.total_orders > 0:
            client.average_order_value = client.total_value / client.total_orders
        else:
            client.average_order_value = Decimal('0.00')

        db.commit()
        db.refresh(client)
        return client
