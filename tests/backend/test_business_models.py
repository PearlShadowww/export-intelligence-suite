"""
Tests for business entity models
"""
import uuid
import pytest
from decimal import Decimal
from datetime import datetime, timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.models import (
    Order, OrderItem, OrderStatus, OrderDocument,
    Vendor, VendorContact, VendorProduct,
    Client, ClientContact, ClientHistory,
    Product, ProductCategory, HSCode,
    Document, DocumentType,
    OrderStatusEnum, OrderPriorityEnum,
    VendorStatusEnum, VendorTypeEnum, ContactTypeEnum,
    ClientStatusEnum, ClientTypeEnum, InteractionTypeEnum, PaymentTermsEnum,
    ProductStatusEnum, UnitOfMeasureEnum,
    DocumentTypeEnum, DocumentStatusEnum, AccessLevelEnum
)
from config.database import Base


@pytest.fixture
def in_memory_db():
    """Create in-memory SQLite database for testing"""
    engine = create_engine(
        "sqlite:///:memory:",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False}
    )
    
    # Create tables
    Base.metadata.create_all(engine)
    
    # Create session
    SessionLocal = sessionmaker(bind=engine)
    session = SessionLocal()
    
    yield session
    
    session.close()


class TestOrderModels:
    """Test Order-related models"""
    
    def test_order_creation(self, in_memory_db):
        """Test Order model creation"""
        # Create a client first
        client = Client(
            client_code="TEST001",
            display_name="Test Client",
            client_type=ClientTypeEnum.INDIVIDUAL
        )
        in_memory_db.add(client)
        in_memory_db.commit()
        
        order = Order(
            order_number="ORD-001",
            title="Test Order",
            client_id=client.id,
            order_date=datetime.utcnow(),
            status=OrderStatusEnum.DRAFT
        )
        in_memory_db.add(order)
        in_memory_db.commit()
        
        assert order.id is not None
        assert order.order_number == "ORD-001"
        assert order.status == OrderStatusEnum.DRAFT
        assert order.client_id == client.id
    
    def test_order_status_transition(self, in_memory_db):
        """Test order status transition validation"""
        client = Client(
            client_code="TEST001",
            display_name="Test Client",
            client_type=ClientTypeEnum.INDIVIDUAL
        )
        in_memory_db.add(client)
        in_memory_db.commit()
        
        order = Order(
            order_number="ORD-001",
            title="Test Order",
            client_id=client.id,
            order_date=datetime.utcnow(),
            status=OrderStatusEnum.DRAFT
        )
        
        # Valid transitions
        assert order.can_transition_to(OrderStatusEnum.PENDING) is True
        assert order.can_transition_to(OrderStatusEnum.CANCELLED) is True
        
        # Invalid transitions
        assert order.can_transition_to(OrderStatusEnum.SHIPPED) is False
        assert order.can_transition_to(OrderStatusEnum.COMPLETED) is False
    
    def test_order_item_creation(self, in_memory_db):
        """Test OrderItem model creation"""
        # Create dependencies
        client = Client(
            client_code="TEST001",
            display_name="Test Client",
            client_type=ClientTypeEnum.INDIVIDUAL
        )
        
        category = ProductCategory(name="Test Category", code="TEST")
        product = Product(
            product_code="PROD-001",
            name="Test Product",
            category=category
        )
        
        order = Order(
            order_number="ORD-001",
            title="Test Order",
            client=client,
            order_date=datetime.utcnow()
        )
        
        in_memory_db.add_all([client, category, product, order])
        in_memory_db.commit()
        
        order_item = OrderItem(
            order_id=order.id,
            product_id=product.id,
            quantity=5,
            unit_price=Decimal('10.00')
        )
        order_item.calculate_subtotal()
        
        in_memory_db.add(order_item)
        in_memory_db.commit()
        
        assert order_item.subtotal == Decimal('50.00')
        assert order_item.quantity == 5
        assert order_item.unit_price == Decimal('10.00')
    
    def test_order_total_calculation(self, in_memory_db):
        """Test order total calculation from items"""
        # Create dependencies
        client = Client(
            client_code="TEST001",
            display_name="Test Client",
            client_type=ClientTypeEnum.INDIVIDUAL
        )
        
        category = ProductCategory(name="Test Category", code="TEST")
        product1 = Product(product_code="PROD-001", name="Product 1", category=category)
        product2 = Product(product_code="PROD-002", name="Product 2", category=category)
        
        order = Order(
            order_number="ORD-001",
            title="Test Order",
            client=client,
            order_date=datetime.utcnow()
        )
        
        in_memory_db.add_all([client, category, product1, product2, order])
        in_memory_db.commit()
        
        # Add order items
        item1 = OrderItem(
            order=order,
            product=product1,
            quantity=2,
            unit_price=Decimal('15.00'),
            subtotal=Decimal('30.00')
        )
        
        item2 = OrderItem(
            order=order,
            product=product2,
            quantity=3,
            unit_price=Decimal('20.00'),
            subtotal=Decimal('60.00')
        )
        
        in_memory_db.add_all([item1, item2])
        in_memory_db.commit()
        
        # Calculate total
        total = order.calculate_total()
        assert total == Decimal('90.00')
        assert order.total_amount == Decimal('90.00')


class TestVendorModels:
    """Test Vendor-related models"""
    
    def test_vendor_creation(self, in_memory_db):
        """Test Vendor model creation"""
        vendor = Vendor(
            vendor_code="VEN-001",
            company_name="Test Vendor Inc.",
            vendor_type=VendorTypeEnum.SUPPLIER,
            status=VendorStatusEnum.ACTIVE,
            email="vendor@test.com"
        )
        in_memory_db.add(vendor)
        in_memory_db.commit()
        
        assert vendor.id is not None
        assert vendor.vendor_code == "VEN-001"
        assert vendor.company_name == "Test Vendor Inc."
        assert vendor.email == "vendor@test.com"
    
    def test_vendor_contact_creation(self, in_memory_db):
        """Test VendorContact model creation"""
        vendor = Vendor(
            vendor_code="VEN-001",
            company_name="Test Vendor Inc.",
            vendor_type=VendorTypeEnum.SUPPLIER
        )
        in_memory_db.add(vendor)
        in_memory_db.commit()
        
        contact = VendorContact(
            vendor_id=vendor.id,
            first_name="John",
            last_name="Doe",
            contact_type=ContactTypeEnum.PRIMARY,
            email="john.doe@vendor.com",
            is_primary=True
        )
        in_memory_db.add(contact)
        in_memory_db.commit()
        
        assert contact.full_name == "John Doe"
        assert contact.is_primary is True
        assert contact.vendor_id == vendor.id
    
    def test_vendor_product_creation(self, in_memory_db):
        """Test VendorProduct model creation"""
        vendor = Vendor(
            vendor_code="VEN-001",
            company_name="Test Vendor Inc.",
            vendor_type=VendorTypeEnum.SUPPLIER
        )
        
        category = ProductCategory(name="Test Category", code="TEST")
        product = Product(
            product_code="PROD-001",
            name="Test Product",
            category=category
        )
        
        in_memory_db.add_all([vendor, category, product])
        in_memory_db.commit()
        
        vendor_product = VendorProduct(
            vendor_id=vendor.id,
            product_id=product.id,
            vendor_product_code="VP-001",
            unit_price=Decimal('25.00'),
            minimum_order_quantity=10,
            is_available=True
        )
        in_memory_db.add(vendor_product)
        in_memory_db.commit()
        
        assert vendor_product.unit_price == Decimal('25.00')
        assert vendor_product.minimum_order_quantity == 10
        assert vendor_product.is_available is True


class TestClientModels:
    """Test Client-related models"""
    
    def test_client_creation(self, in_memory_db):
        """Test Client model creation"""
        client = Client(
            client_code="CLI-001",
            company_name="Test Client Corp",
            display_name="Test Client",
            client_type=ClientTypeEnum.CORPORATION,
            status=ClientStatusEnum.ACTIVE,
            email="client@test.com"
        )
        in_memory_db.add(client)
        in_memory_db.commit()
        
        assert client.id is not None
        assert client.client_code == "CLI-001"
        assert client.company_name == "Test Client Corp"
        assert client.client_type == ClientTypeEnum.CORPORATION
    
    def test_individual_client_full_name(self, in_memory_db):
        """Test individual client full name property"""
        client = Client(
            client_code="CLI-002",
            first_name="Jane",
            last_name="Smith",
            display_name="Jane Smith",
            client_type=ClientTypeEnum.INDIVIDUAL
        )
        
        assert client.full_name == "Jane Smith"
    
    def test_client_contact_creation(self, in_memory_db):
        """Test ClientContact model creation"""
        client = Client(
            client_code="CLI-001",
            display_name="Test Client",
            client_type=ClientTypeEnum.CORPORATION
        )
        in_memory_db.add(client)
        in_memory_db.commit()
        
        contact = ClientContact(
            client_id=client.id,
            first_name="Alice",
            last_name="Johnson",
            title="Purchasing Manager",
            email="alice@client.com",
            is_primary=True,
            is_decision_maker=True
        )
        in_memory_db.add(contact)
        in_memory_db.commit()
        
        assert contact.full_name == "Alice Johnson"
        assert contact.is_decision_maker is True
    
    def test_client_history_creation(self, in_memory_db):
        """Test ClientHistory model creation"""
        client = Client(
            client_code="CLI-001",
            display_name="Test Client",
            client_type=ClientTypeEnum.CORPORATION
        )
        in_memory_db.add(client)
        in_memory_db.commit()
        
        history = ClientHistory(
            client_id=client.id,
            interaction_type=InteractionTypeEnum.PHONE_CALL,
            subject="Initial Contact",
            description="First phone call with client",
            interaction_date=datetime.utcnow(),
            duration_minutes=30,
            follow_up_required=True
        )
        in_memory_db.add(history)
        in_memory_db.commit()
        
        assert history.interaction_type == InteractionTypeEnum.PHONE_CALL
        assert history.duration_minutes == 30
        assert history.follow_up_required is True


class TestProductModels:
    """Test Product-related models"""
    
    def test_product_creation(self, in_memory_db):
        """Test Product model creation"""
        category = ProductCategory(
            name="Electronics",
            code="ELEC",
            description="Electronic products"
        )
        
        hs_code = HSCode(
            code="8517120000",
            description="Telephones for cellular networks",
            chapter="85",
            heading="8517"
        )
        
        in_memory_db.add_all([category, hs_code])
        in_memory_db.commit()
        
        product = Product(
            product_code="PROD-001",
            name="Smartphone",
            description="Latest smartphone model",
            category_id=category.id,
            hs_code_id=hs_code.id,
            base_price=Decimal('599.99'),
            weight=Decimal('0.180'),
            weight_unit=UnitOfMeasureEnum.KILOGRAM
        )
        in_memory_db.add(product)
        in_memory_db.commit()
        
        assert product.product_code == "PROD-001"
        assert product.name == "Smartphone"
        assert product.base_price == Decimal('599.99')
        assert product.category_id == category.id
    
    def test_product_category_hierarchy(self, in_memory_db):
        """Test ProductCategory hierarchy"""
        parent_category = ProductCategory(
            name="Electronics",
            code="ELEC",
            level=0
        )
        in_memory_db.add(parent_category)
        in_memory_db.commit()
        
        child_category = ProductCategory(
            name="Mobile Phones",
            code="MOBILE",
            parent_id=parent_category.id,
            level=1
        )
        in_memory_db.add(child_category)
        in_memory_db.commit()
        
        assert child_category.parent_id == parent_category.id
        assert child_category.full_path == "Electronics > Mobile Phones"
    
    def test_hs_code_validation(self, in_memory_db):
        """Test HSCode validation"""
        hs_code = HSCode(
            code="8517120000",
            description="Test description",
            chapter="85",
            heading="8517"
        )
        
        # Test valid code
        assert hs_code.code == "8517120000"
        
        # Test invalid code should raise validation error
        with pytest.raises(ValueError):
            hs_code.code = "invalid-code"
    
    def test_product_volume_calculation(self, in_memory_db):
        """Test product volume calculation"""
        category = ProductCategory(name="Test", code="TEST")
        in_memory_db.add(category)
        in_memory_db.commit()
        
        product = Product(
            product_code="PROD-001",
            name="Test Product",
            category_id=category.id,
            length=Decimal('10.0'),
            width=Decimal('5.0'),
            height=Decimal('2.0')
        )
        
        volume = product.volume
        assert volume == Decimal('100.0')
    
    def test_product_stock_management(self, in_memory_db):
        """Test product stock management"""
        category = ProductCategory(name="Test", code="TEST")
        in_memory_db.add(category)
        in_memory_db.commit()
        
        product = Product(
            product_code="PROD-001",
            name="Test Product",
            category_id=category.id,
            current_stock=100,
            minimum_stock=20,
            track_inventory=True
        )
        
        # Test stock update
        product.update_stock(-30)
        assert product.current_stock == 70
        
        # Test low stock detection
        product.update_stock(-55)
        assert product.is_low_stock() is True


class TestDocumentModels:
    """Test Document-related models"""
    
    def test_document_type_creation(self, in_memory_db):
        """Test DocumentType model creation"""
        doc_type = DocumentType(
            name="Invoice",
            code="INV",
            description="Commercial invoice documents",
            allowed_file_types="pdf,doc,docx",
            max_file_size=5242880,  # 5MB
            requires_approval=True
        )
        in_memory_db.add(doc_type)
        in_memory_db.commit()
        
        assert doc_type.name == "Invoice"
        assert doc_type.code == "INV"
        assert doc_type.requires_approval is True
    
    def test_document_creation(self, in_memory_db):
        """Test Document model creation"""
        doc_type = DocumentType(
            name="Invoice",
            code="INV",
            description="Commercial invoice documents"
        )
        in_memory_db.add(doc_type)
        in_memory_db.commit()
        
        document = Document(
            title="Invoice #001",
            description="Invoice for order ORD-001",
            document_type_id=doc_type.id,
            file_name="invoice_001.pdf",
            file_path="/documents/invoices/invoice_001.pdf",
            file_size=1024000,
            mime_type="application/pdf",
            status=DocumentStatusEnum.DRAFT
        )
        in_memory_db.add(document)
        in_memory_db.commit()
        
        assert document.title == "Invoice #001"
        assert document.file_name == "invoice_001.pdf"
        assert document.status == DocumentStatusEnum.DRAFT
    
    def test_document_approval_workflow(self, in_memory_db):
        """Test document approval workflow"""
        doc_type = DocumentType(
            name="Contract",
            code="CONTRACT",
            requires_approval=True
        )
        in_memory_db.add(doc_type)
        in_memory_db.commit()
        
        document = Document(
            title="Service Contract",
            document_type_id=doc_type.id,
            file_name="contract.pdf",
            file_path="/documents/contracts/contract.pdf",
            status=DocumentStatusEnum.PENDING_REVIEW
        )
        in_memory_db.add(document)
        in_memory_db.commit()
        
        # Test approval
        user_id = uuid.uuid4()
        document.approve(user_id)
        
        assert document.status == DocumentStatusEnum.APPROVED
        assert document.approved_by == user_id
        assert document.approved_at is not None
        
        # Test rejection
        document.reject("Missing signatures")
        
        assert document.status == DocumentStatusEnum.REJECTED
        assert document.rejection_reason == "Missing signatures"
        assert document.approved_by is None
    
    def test_document_expiry_check(self, in_memory_db):
        """Test document expiry checking"""
        doc_type = DocumentType(
            name="License",
            code="LIC",
            has_expiry=True
        )
        in_memory_db.add(doc_type)
        in_memory_db.commit()
        
        # Create expired document
        expired_document = Document(
            title="Export License",
            document_type_id=doc_type.id,
            file_name="license.pdf",
            file_path="/documents/licenses/license.pdf",
            expiry_date=datetime.utcnow() - timedelta(days=1)
        )
        
        assert expired_document.is_expired is True
        
        # Create valid document
        valid_document = Document(
            title="Export License 2",
            document_type_id=doc_type.id,
            file_name="license2.pdf",
            file_path="/documents/licenses/license2.pdf",
            expiry_date=datetime.utcnow() + timedelta(days=30)
        )
        
        assert valid_document.is_expired is False
    
    def test_document_type_file_validation(self, in_memory_db):
        """Test document type file validation"""
        doc_type = DocumentType(
            name="Image",
            code="IMG",
            allowed_file_types="jpg,jpeg,png,gif",
            max_file_size=2097152  # 2MB
        )
        
        # Test allowed file types
        assert doc_type.is_file_type_allowed("jpg") is True
        assert doc_type.is_file_type_allowed("pdf") is False
        
        # Test file size validation
        assert doc_type.is_file_size_valid(1048576) is True  # 1MB
        assert doc_type.is_file_size_valid(3145728) is False  # 3MB


class TestModelRelationships:
    """Test relationships between models"""
    
    def test_order_client_relationship(self, in_memory_db):
        """Test Order-Client relationship"""
        client = Client(
            client_code="CLI-001",
            display_name="Test Client",
            client_type=ClientTypeEnum.INDIVIDUAL
        )
        
        order = Order(
            order_number="ORD-001",
            title="Test Order",
            client=client,
            order_date=datetime.utcnow()
        )
        
        in_memory_db.add_all([client, order])
        in_memory_db.commit()
        
        # Test relationship access
        assert order.client == client
        assert order in client.orders
    
    def test_vendor_product_relationship(self, in_memory_db):
        """Test Vendor-Product relationship through VendorProduct"""
        vendor = Vendor(
            vendor_code="VEN-001",
            company_name="Test Vendor",
            vendor_type=VendorTypeEnum.SUPPLIER
        )
        
        category = ProductCategory(name="Test Category", code="TEST")
        product = Product(
            product_code="PROD-001",
            name="Test Product",
            category=category
        )
        
        vendor_product = VendorProduct(
            vendor=vendor,
            product=product,
            unit_price=Decimal('10.00')
        )
        
        in_memory_db.add_all([vendor, category, product, vendor_product])
        in_memory_db.commit()
        
        # Test relationships
        assert vendor_product.vendor == vendor
        assert vendor_product.product == product
        assert vendor_product in vendor.products
        assert vendor_product in product.vendor_products