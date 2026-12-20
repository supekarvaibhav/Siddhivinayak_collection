from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.sessions.middleware import SessionMiddleware
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse

from accounts.models import Address
from catalog.models import Category, Product, ProductVariant
from cart.cart import Cart
from orders.models import Order

class CartTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.category = Category.objects.create(name="Men", slug="men")
        self.product = Product.objects.create(name="Test", slug="test", category=self.category, base_price=Decimal("100.00"), is_active=True)
        self.variant = ProductVariant.objects.create(product=self.product, size="M", color="Red", stock=10, sku="T-M-R")

    def _get_request(self):
        from django.contrib.auth.models import AnonymousUser
        request = self.factory.get('/')
        request.user = AnonymousUser()
        middleware = SessionMiddleware(lambda r: None)
        middleware.process_request(request)
        request.session.save()
        return request

    def test_live_pricing(self):
        request = self._get_request()
        cart = Cart(request)
        
        # Add to cart at 100
        cart.add(self.variant, 1)
        self.assertEqual(cart.total_price, Decimal('100.00'))
        
        # Change price in DB to 150
        self.product.base_price = Decimal("150.00")
        self.product.save()
        
        # Cart total should reflect live price
        self.assertEqual(cart.total_price, Decimal('150.00'))


@override_settings(
    DEBUG=True,
    CACHES={'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}},
)
class CheckoutPricingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(username='buyer', email='buyer@example.com')
        cls.address = Address.objects.create(
            user=cls.user, full_name='Test Buyer', phone='9876543210',
            address_line_1='1 Test Road', city='Pune', state='Maharashtra', pincode='411001',
        )
        category = Category.objects.create(name='Shirts', slug='shirts')
        cls.product = Product.objects.create(name='Shirt', category=category, base_price=Decimal('125.50'))
        cls.variant = ProductVariant.objects.create(product=cls.product, size='M', color='Red', sku='SH-M-R', stock=5)

    def add_to_cart(self):
        response = self.client.post(reverse('cart:add'), {'variant_id': self.variant.pk, 'quantity': 2})
        self.assertRedirects(response, reverse('cart:detail'), fetch_redirect_response=False)

    def assert_cart_and_checkout_prices(self, unit_price):
        subtotal = unit_price * 2
        response = self.client.get(reverse('cart:detail'))
        self.assertEqual(response.status_code, 200)
        cart = response.context['cart']
        self.assertEqual(cart.total_price, subtotal)
        estimated_total = subtotal + Decimal('49.00')
        self.assertContains(response, f'₹{estimated_total}')
        self.assertContains(self.client.get(reverse('cart:drawer')), f'₹{estimated_total}')
        row, = list(cart)
        self.assertEqual(row['price'], unit_price)
        self.assertEqual(row['total_price'], subtotal)

        response = self.client.post(reverse('orders:checkout'), {'address_id': self.address.pk})
        order = Order.objects.get(user=self.user)
        self.assertRedirects(response, reverse('payments:initiate', args=[order.pk]), fetch_redirect_response=False)
        self.assertEqual(order.total_amount, subtotal)
        self.assertEqual(order.shipping_amount, Decimal('49.00'))
        self.assertEqual(order.final_amount, subtotal + Decimal('49.00'))
        line = order.items.get(variant=self.variant)
        self.assertEqual(line.quantity, 2)
        self.assertEqual(line.unit_price, unit_price)
        self.assertEqual(line.total_price, subtotal)

    def test_authenticated_cart_uses_sale_started_after_add(self):
        self.client.force_login(self.user)
        self.add_to_cart()
        self.product.sale_price = Decimal('89.35')
        self.product.save(update_fields=['sale_price'])
        self.assert_cart_and_checkout_prices(Decimal('89.35'))

    def test_guest_cart_uses_current_variant_override_after_login(self):
        self.add_to_cart()
        self.variant.price_override = Decimal('138.45')
        self.variant.save(update_fields=['price_override'])
        self.client.force_login(self.user)
        self.assert_cart_and_checkout_prices(Decimal('138.45'))
