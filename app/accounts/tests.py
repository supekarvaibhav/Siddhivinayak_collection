from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from accounts.models import Wishlist
from catalog.models import Category, Product

User = get_user_model()

TEST_STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
}


@override_settings(DEBUG=True, STORAGES=TEST_STORAGES)
class WishlistToggleTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.category = Category.objects.create(name='Sarees', slug='sarees')
        self.product = Product.objects.create(
            name='Silk Saree',
            slug='silk-saree',
            category=self.category,
            base_price=Decimal('2499.00'),
            is_active=True,
        )
        self.user = User.objects.create_user(
            username='buyer1', email='buyer1@example.com', password='Password123!'
        )
        self.toggle_url = reverse('accounts:wishlist_toggle', args=[self.product.id])

    def test_unauthenticated_htmx_returns_hx_redirect_without_html(self):
        response = self.client.post(
            self.toggle_url,
            HTTP_HX_REQUEST='true',
            HTTP_HX_CURRENT_URL='http://testserver/en/product/silk-saree/',
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, b'')
        self.assertEqual(
            response.headers.get('HX-Redirect'),
            '/en/accounts/login/?next=%2Fen%2Fproduct%2Fsilk-saree%2F',
        )

    def test_unauthenticated_htmx_ignores_external_next_url(self):
        response = self.client.post(
            self.toggle_url,
            HTTP_HX_REQUEST='true',
            HTTP_HX_CURRENT_URL='https://evil.example.com/phish',
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.headers.get('HX-Redirect'),
            '/en/accounts/login/?next=%2Fen%2F',
        )

    def test_unauthenticated_ajax_returns_401_json(self):
        response = self.client.post(
            self.toggle_url,
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
            HTTP_REFERER='http://testserver/en/product/silk-saree/',
        )
        self.assertEqual(response.status_code, 401)
        data = response.json()
        self.assertIn('login_url', data)

    def test_unauthenticated_standard_post_redirects_to_login(self):
        response = self.client.post(self.toggle_url)
        self.assertEqual(response.status_code, 302)
        self.assertIn('/en/accounts/login/', response['Location'])

    def test_authenticated_htmx_detail_toggles_icon_only(self):
        self.client.force_login(self.user)

        add_res = self.client.post(self.toggle_url, HTTP_HX_REQUEST='true')
        self.assertEqual(add_res.status_code, 200)
        add_html = add_res.content.decode('utf-8')
        self.assertIn('bi-heart-fill', add_html)
        self.assertIn('text-brand', add_html)
        self.assertNotIn('<button', add_html)
        self.assertTrue(Wishlist.objects.filter(user=self.user, product=self.product).exists())

        remove_res = self.client.post(self.toggle_url, HTTP_HX_REQUEST='true')
        self.assertEqual(remove_res.status_code, 200)
        remove_html = remove_res.content.decode('utf-8')
        self.assertIn('bi-heart ', remove_html)
        self.assertNotIn('bi-heart-fill', remove_html)
        self.assertNotIn('<button', remove_html)
        self.assertFalse(Wishlist.objects.filter(user=self.user, product=self.product).exists())

    def test_authenticated_htmx_card_style_toggles_icon(self):
        self.client.force_login(self.user)

        res = self.client.post(
            self.toggle_url,
            data={'style': 'card'},
            HTTP_HX_REQUEST='true',
        )
        self.assertEqual(res.status_code, 200)
        html = res.content.decode('utf-8')
        self.assertIn('bi-heart-fill', html)
        self.assertIn('wishlistHover', html)
        self.assertNotIn('<button', html)
