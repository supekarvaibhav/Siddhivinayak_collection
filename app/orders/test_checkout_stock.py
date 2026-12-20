from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from accounts.models import Address
from cart.models import CartItem
from catalog.models import Category, Product, ProductVariant
from orders.models import Order, OrderItem


class CheckoutStockTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.customer = get_user_model().objects.create_user(
            username='checkout-shopper', email='shopper@example.test',
        )
        cls.address = Address.objects.create(
            user=cls.customer, full_name='Test Shopper', phone='0000000000',
            address_line_1='1 Example Road', city='Example City',
            state='Maharashtra', pincode='411001',
        )
        category = Category.objects.create(name='Test Shirts', slug='test-shirts')
        price = Decimal('250.00')
        shirt = Product.objects.create(
            category=category, name='Test Shirt', slug='test-shirt', base_price=price,
        )
        cls.blue = ProductVariant.objects.create(
            product=shirt, size='M', color='Blue', sku='TEST-BLUE', stock=5,
        )
        cls.red = ProductVariant.objects.create(
            product=shirt, size='M', color='Red', sku='TEST-RED', stock=8,
        )
        blue_item = CartItem.objects.create(user=cls.customer, variant=cls.blue, quantity=2, price=price)
        red_item = CartItem.objects.create(user=cls.customer, variant=cls.red, quantity=3, price=price)
        # Cart iteration is newest first. Make red the second item on every database.
        CartItem.objects.filter(pk=red_item.pk).update(added_at=blue_item.added_at - timedelta(days=1))

    def setUp(self):
        self.client.force_login(self.customer)

    def test_later_item_shortage_leaves_all_stock_unchanged(self):
        ProductVariant.objects.filter(pk=self.red.pk).update(stock=1)

        response = self.client.post(reverse('orders:checkout'), {'address_id': self.address.pk})

        self.assertRedirects(response, reverse('cart:detail'), fetch_redirect_response=False)
        self.blue.refresh_from_db()
        self.red.refresh_from_db()
        self.assertEqual(self.blue.stock, 5)
        self.assertEqual(self.red.stock, 1)
        self.assertFalse(Order.objects.exists())
        self.assertFalse(OrderItem.objects.exists())

    def test_checkout_reserves_both_variants_and_creates_one_order(self):
        response = self.client.post(reverse('orders:checkout'), {'address_id': self.address.pk})

        order = Order.objects.get()
        self.assertEqual(order.user_id, self.customer.pk)
        self.assertRedirects(
            response, reverse('payments:initiate', args=[order.pk]), fetch_redirect_response=False,
        )
        self.assertCountEqual(
            order.items.values_list('variant_id', 'quantity'),
            [(self.blue.pk, 2), (self.red.pk, 3)],
        )
        self.blue.refresh_from_db()
        self.red.refresh_from_db()
        self.assertEqual(self.blue.stock, 3)
        self.assertEqual(self.red.stock, 5)

    def test_order_write_failure_rolls_back_the_entire_reservation(self):
        with patch.object(OrderItem.objects, 'create', side_effect=RuntimeError('Order write failed')):
            with self.assertLogs('django.request', level='ERROR'), self.assertRaisesMessage(RuntimeError, 'Order write failed'):
                self.client.post(reverse('orders:checkout'), {'address_id': self.address.pk})

        self.blue.refresh_from_db()
        self.red.refresh_from_db()
        self.assertEqual((self.blue.stock, self.red.stock), (5, 8))
        self.assertFalse(Order.objects.exists())
