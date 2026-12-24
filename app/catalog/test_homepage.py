from decimal import Decimal

from django.core.cache import cache
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from catalog.models import Category, Product, ProductReview
from offers.models import Banner


class HomepageTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.url = reverse('catalog:home')
        self.women = Category.objects.create(name='Women', slug='womens')

    def test_default_banner_and_category_links(self):
        sarees = Category.objects.create(name='Sarees', slug='womens-sarees', parent=self.women)
        response = self.client.get(self.url)
        self.assertContains(response, 'class="season"')
        self.assertContains(response, 'fetchpriority="high"', count=1)
        self.assertContains(response, 'href="' + sarees.get_absolute_url() + '"')
        self.assertNotContains(response, 'class="home-collection"')

    def test_campaign_replaces_default_and_prioritises_first_slide(self):
        Banner.objects.create(
            title='Festive', image='banners/main.jpg', image_mobile='banners/phone.jpg',
            link_url='https://example.com/sale', display_order=1,
        )
        Banner.objects.create(title='Summer', image='banners/summer.jpg', display_order=2)
        Banner.objects.create(title='Inactive', image='banners/off.jpg', is_active=False)
        response = self.client.get(self.url)
        self.assertNotContains(response, 'class="season"')
        self.assertContains(response, 'href="https://example.com/sale"')
        self.assertContains(response, 'phone.jpg')
        self.assertContains(response, 'summer.jpg')
        self.assertNotContains(response, 'off.jpg')
        self.assertContains(response, 'fetchpriority="high"', count=1)

    def test_product_sections_share_one_approved_review_query(self):
        for number in range(3):
            product = Product.objects.create(
                name=f'Kurta {number}', category=self.women, base_price=Decimal('850'),
                is_new_arrival=True, is_featured=True,
            )
            for rating, approved in [(5, True), (4, True), (1, False)]:
                ProductReview.objects.create(
                    product=product, rating=rating, customer_name='Buyer',
                    comment='Fit', is_approved=approved,
                )
        with CaptureQueriesContext(connection) as queries:
            response = self.client.get(self.url)
        self.assertEqual(sum('catalog_productreview' in q['sql'] for q in queries), 1)
        self.assertContains(response, '<span>4.5</span>')
        for section in ('arrivals', 'womens', 'featured'):
            self.assertContains(response, f'id="quick-view-modal-{section}-{product.pk}"', count=1)

    def test_featured_link_filters_the_shop(self):
        for name, featured in [('Selected', True), ('Regular', False)]:
            Product.objects.create(
                name=name, category=self.women, base_price=Decimal('850'), is_featured=featured,
            )
        response = self.client.get(reverse('catalog:shop'), {'featured': 'true'})
        self.assertEqual([p.name for p in response.context['products']], ['Selected'])
