from django.test import TestCase
from decimal import Decimal
from catalog.models import Category, Product, ProductVariant
from orders.models import Order, OrderItem
from django.contrib.auth import get_user_model

User = get_user_model()

class OrderStockTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Men", slug="men")
        self.product = Product.objects.create(
            name="Test Shirt",
            slug="test-shirt",
            category=self.category,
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

    def test_finalize_payment_sets_status_paid(self):
        from payments.services import finalize_payment
        order = Order.objects.create(user=self.user, total_amount=Decimal('1000.00'), final_amount=Decimal('1000.00'), razorpay_order_id='order_test')
        OrderItem.objects.create(order=order, product=self.product, variant=self.variant, quantity=3, unit_price=Decimal('1000.00'), total_price=Decimal('3000.00'))
        
        # Act
        finalize_payment(order, 'pay_test')
        
        # Assert
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PAID)

    def test_cancel_order_restores_stock(self):
        from django.urls import reverse
        from django.test import Client
        order = Order.objects.create(
            user=self.user,
            total_amount=Decimal('1000.00'),
            final_amount=Decimal('1000.00'),
            status=Order.Status.PAID
        )
        OrderItem.objects.create(
            order=order,
            product=self.product,
            variant=self.variant,
            quantity=2,
            unit_price=Decimal('500.00'),
            total_price=Decimal('1000.00')
        )
        # Variant stock starts at 5. Let's simulate post-payment stock = 3
        self.variant.stock = 3
        self.variant.save()

        client = Client()
        client.force_login(self.user)
        response = client.post(
            reverse('orders:cancel', args=[order.id]),
            {'cancellation_reason': 'Changed mind'},
            follow=True
        )
        self.assertEqual(response.status_code, 200)

        # Check stock is atomically restored
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock, 5)

        # Check order status is CANCELLED
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.CANCELLED)
        self.assertEqual(order.cancellation_reason, 'Changed mind')
        self.assertIsNotNone(order.cancelled_at)

    def test_return_request_creation(self):
        from django.urls import reverse
        from django.test import Client
        from orders.models import OrderReturnRequest
        order = Order.objects.create(
            user=self.user,
            total_amount=Decimal('1000.00'),
            final_amount=Decimal('1000.00'),
            status=Order.Status.DELIVERED
        )
        client = Client()
        client.force_login(self.user)
        response = client.post(
            reverse('orders:return_request', args=[order.id]),
            {
                'request_type': 'exchange',
                'reason': 'size_too_small',
                'details': 'Need size L instead of M'
            },
            follow=True
        )
        self.assertEqual(response.status_code, 200)

        req = OrderReturnRequest.objects.filter(order=order).first()
        self.assertIsNotNone(req)
        self.assertEqual(req.request_type, 'exchange')
        self.assertEqual(req.reason, 'size_too_small')
        self.assertEqual(req.status, OrderReturnRequest.Status.REQUESTED)

