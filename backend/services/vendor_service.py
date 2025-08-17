"""
Vendor management service for handling vendor operations and business logic.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import and_, asc, desc, func, or_
from sqlalchemy.orm import Session, joinedload

from backend.models.vendor import (
    Vendor,
    VendorContact,
    VendorProduct,
    VendorStatusEnum,
    VendorTypeEnum,
    ContactTypeEnum,
)
from backend.models.product import Product


class VendorValidationError(Exception):
    """Custom exception for vendor validation errors"""
    pass


class VendorBusinessRuleError(Exception):
    """Custom exception for vendor business rule violations"""
    pass


class VendorService:
    """Service class for vendor management operations"""

    # -----------------------
    # Vendor CRUD operations
    # -----------------------
    @staticmethod
    def create_vendor(
        db: Session,
        company_name: str,
        vendor_code: str,
        email: Optional[str] = None,
        phone: Optional[str] = None,
        website: Optional[str] = None,
        vendor_type: VendorTypeEnum = VendorTypeEnum.SUPPLIER,
        status: VendorStatusEnum = VendorStatusEnum.PENDING_APPROVAL,
        address: Optional[Dict[str, Optional[str]]] = None,
        tax_id: Optional[str] = None,
        registration_number: Optional[str] = None,
        created_by: Optional[uuid.UUID] = None,
    ) -> Vendor:
        """
        Create a new vendor with basic information.
        """
        # Uniqueness check for vendor_code
        existing = db.query(Vendor).filter(Vendor.vendor_code == vendor_code).first()
        if existing:
            raise VendorValidationError("Vendor code already exists")

        address = address or {}
        vendor = Vendor(
            company_name=company_name,
            vendor_code=vendor_code,
            email=email,
            phone=phone,
            website=website,
            vendor_type=vendor_type,
            status=status,
            address_line1=address.get("address_line1"),
            address_line2=address.get("address_line2"),
            city=address.get("city"),
            state_province=address.get("state_province"),
            postal_code=address.get("postal_code"),
            country=address.get("country"),
            tax_id=tax_id,
            registration_number=registration_number,
        )
        vendor.save(db, created_by)
        return vendor

    @staticmethod
    def get_vendor_by_id(
        db: Session, vendor_id: uuid.UUID, include_inactive: bool = True
    ) -> Optional[Vendor]:
        """
        Get a vendor by ID with related contacts and products.
        """
        query = db.query(Vendor).options(
            joinedload(Vendor.contacts),
            joinedload(Vendor.products).joinedload(VendorProduct.product),
        )
        if not include_inactive:
            query = query.filter(Vendor.is_active == True)
        return query.filter(Vendor.id == vendor_id).first()

    @staticmethod
    def get_vendor_by_code(db: Session, vendor_code: str) -> Optional[Vendor]:
        return db.query(Vendor).filter(Vendor.vendor_code == vendor_code).first()

    @staticmethod
    def update_vendor(
        db: Session,
        vendor_id: uuid.UUID,
        update_data: Dict[str, Any],
        updated_by: Optional[uuid.UUID] = None,
    ) -> Vendor:
        """
        Update vendor details. Protected fields will be ignored.
        """
        vendor = VendorService.get_vendor_by_id(db, vendor_id)
        if not vendor:
            raise VendorValidationError("Vendor not found")

        # Disallow updates to immutable/sensitive fields
        blocked = {"id", "vendor_code", "created_at", "created_by", "total_value", "total_orders"}
        filtered = {k: v for k, v in update_data.items() if k not in blocked}
        
        vendor.update_from_dict(filtered)
        vendor.updated_by = updated_by
        db.commit()
        return vendor

    @staticmethod
    def set_vendor_status(
        db: Session,
        vendor_id: uuid.UUID,
        status: VendorStatusEnum,
        updated_by: Optional[uuid.UUID] = None,
    ) -> Vendor:
        vendor = VendorService.get_vendor_by_id(db, vendor_id)
        if not vendor:
            raise VendorValidationError("Vendor not found")
        vendor.status = status
        vendor.updated_by = updated_by
        db.commit()
        return vendor

    # -----------------------
    # Vendor search and list
    # -----------------------
    @staticmethod
    def search_vendors(
        db: Session,
        query_text: Optional[str] = None,
        status: Optional[VendorStatusEnum] = None,
        vendor_type: Optional[VendorTypeEnum] = None,
        country: Optional[str] = None,
        min_rating: Optional[Decimal] = None,
        sort_by: str = "company_name",
        sort_dir: str = "asc",
        page: int = 1,
        limit: int = 20,
    ) -> Tuple[List[Vendor], int]:
        """
        Search and paginate vendors.
        Returns (vendors, total_count)
        """
        q = db.query(Vendor)

        if query_text:
            like = f"%{query_text.lower()}%"
            q = q.filter(
                or_(
                    func.lower(Vendor.company_name).like(like),
                    func.lower(Vendor.display_name).like(like),
                    func.lower(Vendor.vendor_code).like(like),
                    func.lower(Vendor.email).like(like),
                    func.lower(Vendor.website).like(like),
                )
            )
        if status:
            q = q.filter(Vendor.status == status)
        if vendor_type:
            q = q.filter(Vendor.vendor_type == vendor_type)
        if country:
            q = q.filter(func.lower(Vendor.country) == country.lower())
        if min_rating is not None:
            q = q.filter(Vendor.rating >= min_rating)

        total = q.count()

        # Sorting
        order_col = {
            "company_name": Vendor.company_name,
            "vendor_code": Vendor.vendor_code,
            "status": Vendor.status,
            "rating": Vendor.rating,
            "total_orders": Vendor.total_orders,
            "total_value": Vendor.total_value,
            "last_order_date": Vendor.last_order_date,
        }.get(sort_by, Vendor.company_name)
        q = q.order_by(asc(order_col) if sort_dir == "asc" else desc(order_col))

        # Pagination
        page = max(page, 1)
        offset = (page - 1) * max(limit, 1)
        items = q.offset(offset).limit(limit).all()
        return items, total

    # -----------------------
    # Vendor contacts
    # -----------------------
    @staticmethod
    def add_contact(
        db: Session,
        vendor_id: uuid.UUID,
        first_name: str,
        last_name: str,
        email: Optional[str] = None,
        phone: Optional[str] = None,
        mobile: Optional[str] = None,
        title: Optional[str] = None,
        contact_type: ContactTypeEnum = ContactTypeEnum.PRIMARY,
        is_primary: bool = False,
        created_by: Optional[uuid.UUID] = None,
    ) -> VendorContact:
        vendor = VendorService.get_vendor_by_id(db, vendor_id)
        if not vendor:
            raise VendorValidationError("Vendor not found")

        # If setting as primary, unset other primaries
        if is_primary:
            db.query(VendorContact).filter(VendorContact.vendor_id == vendor_id).update({VendorContact.is_primary: False})

        contact = VendorContact(
            vendor_id=vendor_id,
            first_name=first_name,
            last_name=last_name,
            email=email,
            phone=phone,
            mobile=mobile,
            title=title,
            contact_type=contact_type,
            is_primary=is_primary,
        )
        contact.save(db, created_by)
        return contact

    @staticmethod
    def update_contact(
        db: Session,
        contact_id: uuid.UUID,
        update_data: Dict[str, Any],
        updated_by: Optional[uuid.UUID] = None,
    ) -> VendorContact:
        contact = db.query(VendorContact).filter(VendorContact.id == contact_id).first()
        if not contact:
            raise VendorValidationError("Vendor contact not found")

        # Handle primary switch
        if update_data.get("is_primary"):
            db.query(VendorContact).filter(VendorContact.vendor_id == contact.vendor_id).update({VendorContact.is_primary: False})

        contact.update_from_dict(update_data)
        contact.updated_by = updated_by
        db.commit()
        return contact

    @staticmethod
    def remove_contact(db: Session, contact_id: uuid.UUID) -> bool:
        contact = db.query(VendorContact).filter(VendorContact.id == contact_id).first()
        if not contact:
            raise VendorValidationError("Vendor contact not found")
        db.delete(contact)
        db.commit()
        return True

    # -----------------------
    # Vendor products
    # -----------------------
    @staticmethod
    def add_vendor_product(
        db: Session,
        vendor_id: uuid.UUID,
        product_id: uuid.UUID,
        unit_price: Decimal,
        currency: str = "USD",
        minimum_order_quantity: int = 1,
        is_available: bool = True,
        lead_time_days: Optional[int] = None,
        stock_quantity: Optional[int] = None,
        vendor_product_code: Optional[str] = None,
        vendor_product_name: Optional[str] = None,
        price_effective_date: Optional[datetime] = None,
        created_by: Optional[uuid.UUID] = None,
    ) -> VendorProduct:
        # Validate vendor
        vendor = VendorService.get_vendor_by_id(db, vendor_id)
        if not vendor:
            raise VendorValidationError("Vendor not found")
        # Validate product
        product = db.query(Product).filter(Product.id == product_id).first()
        if not product:
            raise VendorValidationError("Product not found")

        # Prevent duplicate pair
        existing = (
            db.query(VendorProduct)
            .filter(and_(VendorProduct.vendor_id == vendor_id, VendorProduct.product_id == product_id))
            .first()
        )
        if existing:
            raise VendorValidationError("Product already exists for vendor")

        vp = VendorProduct(
            vendor_id=vendor_id,
            product_id=product_id,
            unit_price=unit_price,
            currency=currency.upper(),
            minimum_order_quantity=minimum_order_quantity,
            is_available=is_available,
            lead_time_days=lead_time_days,
            stock_quantity=stock_quantity,
            vendor_product_code=vendor_product_code,
            vendor_product_name=vendor_product_name,
            price_effective_date=price_effective_date or datetime.utcnow(),
            last_updated_date=datetime.utcnow(),
        )
        vp.save(db, created_by)
        return vp

    @staticmethod
    def update_vendor_product(
        db: Session,
        vendor_product_id: uuid.UUID,
        update_data: Dict[str, Any],
        updated_by: Optional[uuid.UUID] = None,
    ) -> VendorProduct:
        vp = db.query(VendorProduct).filter(VendorProduct.id == vendor_product_id).first()
        if not vp:
            raise VendorValidationError("Vendor product not found")

        # If price changes, bump price_effective_date
        price_will_change = "unit_price" in update_data and update_data["unit_price"] != vp.unit_price
        vp.update_from_dict(update_data)
        if price_will_change:
            vp.price_effective_date = datetime.utcnow()
        vp.last_updated_date = datetime.utcnow()
        vp.updated_by = updated_by
        db.commit()
        return vp

    @staticmethod
    def remove_vendor_product(db: Session, vendor_product_id: uuid.UUID) -> bool:
        vp = db.query(VendorProduct).filter(VendorProduct.id == vendor_product_id).first()
        if not vp:
            raise VendorValidationError("Vendor product not found")
        db.delete(vp)
        db.commit()
        return True

    @staticmethod
    def list_vendor_products(
        db: Session,
        vendor_id: uuid.UUID,
        only_available: bool = False,
        min_price: Optional[Decimal] = None,
        max_price: Optional[Decimal] = None,
        sort_by: str = "vendor_product_name",
        sort_dir: str = "asc",
        page: int = 1,
        limit: int = 20,
    ) -> Tuple[List[VendorProduct], int]:
        q = (
            db.query(VendorProduct)
            .options(joinedload(VendorProduct.product))
            .filter(VendorProduct.vendor_id == vendor_id)
        )
        if only_available:
            q = q.filter(VendorProduct.is_available == True)
        if min_price is not None:
            q = q.filter(VendorProduct.unit_price >= min_price)
        if max_price is not None:
            q = q.filter(VendorProduct.unit_price <= max_price)

        total = q.count()

        order_col = {
            "vendor_product_name": VendorProduct.vendor_product_name,
            "unit_price": VendorProduct.unit_price,
            "stock_quantity": VendorProduct.stock_quantity,
            "last_updated_date": VendorProduct.last_updated_date,
        }.get(sort_by, VendorProduct.vendor_product_name)
        q = q.order_by(asc(order_col) if sort_dir == "asc" else desc(order_col))

        page = max(page, 1)
        offset = (page - 1) * max(limit, 1)
        items = q.offset(offset).limit(limit).all()
        return items, total

    # -----------------------
    # Performance helpers
    # -----------------------
    @staticmethod
    def update_performance(
        db: Session,
        vendor_id: uuid.UUID,
        order_count_delta: Optional[int] = None,
        order_value_delta: Optional[Decimal] = None,
        updated_by: Optional[uuid.UUID] = None,
    ) -> Vendor:
        vendor = VendorService.get_vendor_by_id(db, vendor_id)
        if not vendor:
            raise VendorValidationError("Vendor not found")
        vendor.update_performance_metrics(order_count_delta, order_value_delta)
        vendor.updated_by = updated_by
        db.commit()
        return vendor
