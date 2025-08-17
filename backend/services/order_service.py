"""
Order management service for handling order operations and business logic.
"""

import uuid
from decimal import Decimal
from typing import List, Optional, Dict, Any, Tuple
from datetime import datetime, timedelta
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import and_, or_, desc, asc, func, case

from backend.models.order import (
    Order, OrderItem, OrderStatus, OrderDocument,
    OrderStatusEnum, OrderPriorityEnum
)
from backend.models.client import Client
from backend.models.product import Product
from backend.models.document import Document


class OrderValidationError(Exception):
    """Custom exception for order validation errors"""
    pass


class OrderBusinessRuleError(Exception):
    """Custom exception for order business rule violations"""
    pass


class OrderService:
    """Service class for order management operations"""
    
    @staticmethod
    def create_order(
        db: Session,
        client_id: uuid.UUID,
        title: str,
        description: Optional[str] = None,
        priority: OrderPriorityEnum = OrderPriorityEnum.NORMAL,
        expected_delivery_date: Optional[datetime] = None,
        currency: str = 'USD',
        created_by: Optional[uuid.UUID] = None
    ) -> Order:
        """
        Create a new order.
        
        Args:
            db: Database session
            client_id: ID of the client placing the order
            title: Order title or description
            description: Detailed order description
            priority: Order priority level
            expected_delivery_date: Expected delivery date
            currency: Currency code (ISO 4217)
            created_by: ID of user creating the order
            
        Returns:
            Created order object
            
        Raises:
            OrderValidationError: If validation fails
        """
        # Validate client exists
        client = db.query(Client).filter(Client.id == client_id).first()
        if not client:
            raise OrderValidationError("Client not found")
        
        if not client.is_active:
            raise OrderValidationError("Cannot create order for inactive client")
        
        # Generate unique order number
        order_number = OrderService._generate_order_number(db)
        
        # Create order
        order = Order(
            order_number=order_number,
            title=title,
            description=description,
            client_id=client_id,
            priority=priority,
            status=OrderStatusEnum.DRAFT,
            order_date=datetime.utcnow(),
            expected_delivery_date=expected_delivery_date,
            currency=currency.upper(),
            total_amount=Decimal('0.00')
        )
        
        order.save(db, created_by)
        
        # Create initial status record
        OrderService._create_status_record(
            db, order.id, OrderStatusEnum.DRAFT, None,
            "Order created", created_by
        )
        
        return order
    
    @staticmethod
    def get_order_by_id(
        db: Session, 
        order_id: uuid.UUID, 
        include_inactive: bool = False
    ) -> Optional[Order]:
        """
        Get order by ID with related data.
        
        Args:
            db: Database session
            order_id: Order UUID
            include_inactive: Whether to include inactive orders
            
        Returns:
            Order object or None
        """
        query = db.query(Order).options(
            joinedload(Order.client),
            joinedload(Order.order_items).joinedload(OrderItem.product),
            joinedload(Order.order_statuses),
            joinedload(Order.order_documents).joinedload(OrderDocument.document)
        )
        
        if not include_inactive:
            query = query.filter(Order.is_active == True)
        
        return query.filter(Order.id == order_id).first()
    
    @staticmethod
    def get_order_by_number(
        db: Session, 
        order_number: str
    ) -> Optional[Order]:
        """
        Get order by order number.
        
        Args:
            db: Database session
            order_number: Order number to search for
            
        Returns:
            Order object or None
        """
        return db.query(Order).filter(Order.order_number == order_number).first()

    @staticmethod
    def get_orders(
        db: Session,
        skip: int = 0,
        limit: int = 100,
        sort_by: str = "created_at",
        sort_order: str = "desc",
        filters: Optional[Dict[str, Any]] = None
    ) -> Tuple[List[Order], int]:
        """
        Get a list of orders with filtering, sorting, and pagination.

        Args:
            db: Database session
            skip: Number of records to skip for pagination
            limit: Maximum number of records to return
            sort_by: Field to sort by
            sort_order: Sort order ('asc' or 'desc')
            filters: Dictionary of filters to apply

        Returns:
            A tuple containing the list of orders and the total count
        """
        query = db.query(Order)

        if filters:
            if "client_id" in filters and filters["client_id"]:
                query = query.filter(Order.client_id == filters["client_id"])
            if "status" in filters and filters["status"]:
                query = query.filter(Order.status == filters["status"])
            if "priority" in filters and filters["priority"]:
                query = query.filter(Order.priority == filters["priority"])
            if "start_date" in filters and filters["start_date"]:
                query = query.filter(Order.order_date >= filters["start_date"])
            if "end_date" in filters and filters["end_date"]:
                query = query.filter(Order.order_date <= filters["end_date"])
            if "search" in filters and filters["search"]:
                search_term = f"%{filters['search']}%"
                query = query.filter(
                    or_(
                        Order.order_number.ilike(search_term),
                        Order.title.ilike(search_term)
                    )
                )

        total_count = query.count()

        sort_column = getattr(Order, sort_by, Order.created_at)
        if sort_order == "desc":
            query = query.order_by(desc(sort_column))
        else:
            query = query.order_by(asc(sort_column))

        orders = query.offset(skip).limit(limit).all()

        return orders, total_count
    
    @staticmethod
    def update_order(
        db: Session,
        order_id: uuid.UUID,
        update_data: Dict[str, Any],
        updated_by: Optional[uuid.UUID] = None
    ) -> Order:
        """
        Update order information.
        
        Args:
            db: Database session
            order_id: Order UUID
            update_data: Dictionary of fields to update
            updated_by: ID of user performing the update
            
        Returns:
            Updated order object
            
        Raises:
            OrderValidationError: If order not found or validation fails
        """
        order = OrderService.get_order_by_id(db, order_id)
        if not order:
            raise OrderValidationError("Order not found")
        
        # Check if order can be updated
        if order.status in [OrderStatusEnum.COMPLETED, OrderStatusEnum.CANCELLED]:
            raise OrderBusinessRuleError("Cannot update completed or cancelled orders")
        
        # Remove sensitive fields from update
        sensitive_fields = ['id', 'order_number', 'created_at', 'created_by', 'total_amount']
        filtered_data = {k: v for k, v in update_data.items() if k not in sensitive_fields}
        
        # Validate client change if provided
        if 'client_id' in filtered_data:
            client = db.query(Client).filter(Client.id == filtered_data['client_id']).first()
            if not client or not client.is_active:
                raise OrderValidationError("Invalid or inactive client")
        
        order.update_from_dict(filtered_data)
        order.updated_by = updated_by
        
        db.commit()
        return order
    
    @staticmethod
    def update_order_status(
        db: Session,
        order_id: uuid.UUID,
        new_status: OrderStatusEnum,
        reason: Optional[str] = None,
        notes: Optional[str] = None,
        updated_by: Optional[uuid.UUID] = None
    ) -> Order:
        """
        Update order status with validation and history tracking.
        
        Args:
            db: Database session
            order_id: Order UUID
            new_status: New status to set
            reason: Reason for status change
            notes: Additional notes
            updated_by: ID of user performing the update
            
        Returns:
            Updated order object
            
        Raises:
            OrderValidationError: If order not found
            OrderBusinessRuleError: If status transition is invalid
        """
        order = OrderService.get_order_by_id(db, order_id)
        if not order:
            raise OrderValidationError("Order not found")
        
        # Check if status transition is valid
        if not order.can_transition_to(new_status):
            raise OrderBusinessRuleError(
                f"Cannot transition from {order.status.value} to {new_status.value}"
            )
        
        previous_status = order.status
        order.status = new_status
        order.updated_by = updated_by
        
        # Update delivery date if delivered
        if new_status == OrderStatusEnum.DELIVERED and not order.actual_delivery_date:
            order.actual_delivery_date = datetime.utcnow()
        
        # Create status history record
        OrderService._create_status_record(
            db, order_id, new_status, previous_status, reason, updated_by, notes
        )
        
        db.commit()
        return order
    
    @staticmethod
    def add_order_item(
        db: Session,
        order_id: uuid.UUID,
        product_id: uuid.UUID,
        quantity: int,
        unit_price: Decimal,
        specifications: Optional[str] = None,
        created_by: Optional[uuid.UUID] = None
    ) -> OrderItem:
        """
        Add an item to an order.
        
        Args:
            db: Database session
            order_id: Order UUID
            product_id: Product UUID
            quantity: Quantity of the product
            unit_price: Unit price of the product
            specifications: Special specifications
            created_by: ID of user adding the item
            
        Returns:
            Created order item
            
        Raises:
            OrderValidationError: If validation fails
            OrderBusinessRuleError: If business rules are violated
        """
        order = OrderService.get_order_by_id(db, order_id)
        if not order:
            raise OrderValidationError("Order not found")
        
        # Check if order can be modified
        if order.status not in [OrderStatusEnum.DRAFT, OrderStatusEnum.PENDING]:
            raise OrderBusinessRuleError("Cannot modify items in confirmed orders")
        
        # Validate product exists
        product = db.query(Product).filter(Product.id == product_id).first()
        if not product:
            raise OrderValidationError("Product not found")
        
        if not product.is_active:
            raise OrderValidationError("Cannot add inactive product to order")
        
        # Check if item already exists for this product
        existing_item = db.query(OrderItem).filter(
            and_(OrderItem.order_id == order_id, OrderItem.product_id == product_id)
        ).first()
        
        if existing_item:
            # Update existing item
            existing_item.quantity += quantity
            existing_item.calculate_subtotal()
            existing_item.updated_by = created_by
            order_item = existing_item
        else:
            # Create new item
            order_item = OrderItem(
                order_id=order_id,
                product_id=product_id,
                quantity=quantity,
                unit_price=unit_price,
                specifications=specifications
            )
            order_item.calculate_subtotal()
            order_item.save(db, created_by)
        
        # Recalculate order total
        order.calculate_total()
        order.updated_by = created_by
        
        db.commit()
        return order_item
    
    @staticmethod
    def update_order_item(
        db: Session,
        item_id: uuid.UUID,
        update_data: Dict[str, Any],
        updated_by: Optional[uuid.UUID] = None
    ) -> OrderItem:
        """
        Update an order item.
        
        Args:
            db: Database session
            item_id: Order item UUID
            update_data: Dictionary of fields to update
            updated_by: ID of user performing the update
            
        Returns:
            Updated order item
            
        Raises:
            OrderValidationError: If item not found or validation fails
        """
        order_item = db.query(OrderItem).filter(OrderItem.id == item_id).first()
        if not order_item:
            raise OrderValidationError("Order item not found")
        
        order = OrderService.get_order_by_id(db, order_item.order_id)
        if order.status not in [OrderStatusEnum.DRAFT, OrderStatusEnum.PENDING]:
            raise OrderBusinessRuleError("Cannot modify items in confirmed orders")
        
        # Update item
        order_item.update_from_dict(update_data)
        order_item.calculate_subtotal()
        order_item.updated_by = updated_by
        
        # Recalculate order total
        order.calculate_total()
        order.updated_by = updated_by
        
        db.commit()
        return order_item
    
    @staticmethod
    def remove_order_item(
        db: Session,
        item_id: uuid.UUID,
        removed_by: Optional[uuid.UUID] = None
    ) -> bool:
        """
        Remove an item from an order.
        
        Args:
            db: Database session
            item_id: Order item UUID
            removed_by: ID of user removing the item
            
        Returns:
            True if item was removed
            
        Raises:
            OrderValidationError: If item not found
            OrderBusinessRuleError: If business rules are violated
        """
        order_item = db.query(OrderItem).filter(OrderItem.id == item_id).first()
        if not order_item:
            raise OrderValidationError("Order item not found")
        
        order = OrderService.get_order_by_id(db, order_item.order_id)
        if order.status not in [OrderStatusEnum.DRAFT, OrderStatusEnum.PENDING]:
            raise OrderBusinessRuleError("Cannot modify items in confirmed orders")
        
        # Remove item
        db.delete(order_item)
        
        # Recalculate order total
        order.calculate_total()
        order.updated_by = removed_by
        
        db.commit()
        return True
    
    @staticmethod
    def attach_document_to_order(
        db: Session,
        order_id: uuid.UUID,
        document_id: uuid.UUID,
        document_purpose: Optional[str] = None,
        is_required: bool = False,
        created_by: Optional[uuid.UUID] = None
    ) -> OrderDocument:
        """
        Attach a document to an order.
        
        Args:
            db: Database session
            order_id: Order UUID
            document_id: Document UUID
            document_purpose: Purpose of the document
            is_required: Whether document is required
            created_by: ID of user attaching the document
            
        Returns:
            Created order document association
            
        Raises:
            OrderValidationError: If validation fails
        """
        # Validate order exists
        order = OrderService.get_order_by_id(db, order_id)
        if not order:
            raise OrderValidationError("Order not found")
        
        # Validate document exists
        document = db.query(Document).filter(Document.id == document_id).first()
        if not document:
            raise OrderValidationError("Document not found")
        
        # Check if association already exists
        existing = db.query(OrderDocument).filter(
            and_(OrderDocument.order_id == order_id, OrderDocument.document_id == document_id)
        ).first()
        
        if existing:
            raise OrderValidationError("Document already attached to order")
        
        # Create association
        order_document = OrderDocument(
            order_id=order_id,
            document_id=document_id,
            document_purpose=document_purpose,
            is_required='true' if is_required else 'false'
        )
        
        order_document.save(db, created_by)
        return order_document