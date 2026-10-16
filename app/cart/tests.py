from django.test import TestCase, RequestFactory
from django.contrib.sessions.middleware import SessionMiddleware
from decimal import Decimal
from catalog.models import Category, Product, ProductVariant
from cart.cart import Cart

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
