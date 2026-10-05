from django.test import TestCase
from decimal import Decimal
from catalog.models import Product, ProductVariant
from orders.models import Order, OrderItem
from django.contrib.auth import get_user_model

User = get_user_model()

class OrderStockTests(TestCase):
    def setUp(self):
        self.product = Product.objects.create(
            name="Test Shirt",
            slug="test-shirt",
            base_price=Decimal("1000.00"),
            is_active=True
        )
        self.variant = ProductVariant.objects.create(
            product=self.product,
            size="M",
            color="Red",
            stock=5,
            sku="TS-M-R"
        )
        self.user = User.objects.create_user(username="testuser", email="test@test.com")

    def test_finalize_payment_reduces_stock(self):
        from payments.services import finalize_payment
        order = Order.objects.create(user=self.user, total_amount=Decimal('1000.00'), final_amount=Decimal('1000.00'))
        OrderItem.objects.create(order=order, product=self.product, variant=self.variant, quantity=3, unit_price=Decimal('1000.00'), total_price=Decimal('3000.00'))
        
        # Act
        finalize_payment(order)
        
        # Assert
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock, 2)
        self.assertEqual(order.status, Order.Status.PAID)

    def test_finalize_payment_cannot_go_negative(self):
        from payments.services import finalize_payment
        order = Order.objects.create(user=self.user, total_amount=Decimal('1000.00'), final_amount=Decimal('1000.00'))
        OrderItem.objects.create(order=order, product=self.product, variant=self.variant, quantity=10, unit_price=Decimal('1000.00'), total_price=Decimal('10000.00'))
        
        # Act
        finalize_payment(order)
        
        # Assert
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock, 0)
