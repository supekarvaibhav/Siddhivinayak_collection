from decimal import Decimal
from django.test import TestCase, Client
from django.contrib.auth import get_user_model
from catalog.models import Category, Product, ProductReview
from delivery.utils import check_pincode_serviceability

User = get_user_model()


class ProductReviewTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Sarees", slug="sarees")
        self.product = Product.objects.create(
            name="Silk Saree",
            slug="silk-saree",
            category=self.category,
            base_price=Decimal("2500.00"),
            is_active=True
        )
        self.user1 = User.objects.create_user(username="reviewer1", email="rev1@test.com")
        self.user2 = User.objects.create_user(username="reviewer2", email="rev2@test.com")

    def test_review_ratings_and_aggregates(self):
        # Product starts with no reviews
        self.assertEqual(self.product.review_count, 0)
        self.assertEqual(self.product.average_rating, 0.0)

        # Create 2 approved reviews
        ProductReview.objects.create(
            product=self.product,
            user=self.user1,
            customer_name="Rev 1",
            rating=5,
            headline="Magnificent saree",
            comment="The silk is truly authentic and gorgeous.",
            fit_rating=ProductReview.FitRating.TRUE_TO_SIZE,
            is_approved=True
        )
        ProductReview.objects.create(
            product=self.product,
            user=self.user2,
            customer_name="Rev 2",
            rating=4,
            headline="Very nice",
            comment="Loved the colors and fast delivery.",
            fit_rating=ProductReview.FitRating.TRUE_TO_SIZE,
            is_approved=True
        )

        # Re-fetch or verify properties
        self.assertEqual(self.product.review_count, 2)
        self.assertEqual(self.product.average_rating, 4.5)

        # Rating breakdown percentages
        breakdown = self.product.rating_breakdown
        self.assertEqual(len(breakdown), 5)
        self.assertEqual(breakdown[0]['star'], 5)
        self.assertEqual(breakdown[0]['count'], 1)
        self.assertEqual(breakdown[0]['percent'], 50)
        self.assertEqual(breakdown[1]['star'], 4)
        self.assertEqual(breakdown[1]['count'], 1)
        self.assertEqual(breakdown[1]['percent'], 50)

        # Fit breakdown
        fit = self.product.fit_breakdown
        self.assertEqual(fit['true_to_size'], 100)

    def test_unapproved_review_not_counted(self):
        ProductReview.objects.create(
            product=self.product,
            user=self.user1,
            customer_name="Pending Reviewer",
            rating=1,
            headline="Waiting moderation",
            comment="Should not affect average rating until approved.",
            is_approved=False
        )
        self.assertEqual(self.product.review_count, 0)
        self.assertEqual(self.product.average_rating, 0.0)


class DeliveryPincodeTests(TestCase):
    def test_valid_maharashtra_pincode(self):
        res = check_pincode_serviceability("413512")
        self.assertTrue(res['success'])
        self.assertEqual(res['zone'], 'Maharashtra & Goa (Local Zone)')
        self.assertTrue(res['cod_available'])

    def test_metro_pincode(self):
        res = check_pincode_serviceability("110001")
        self.assertTrue(res['success'])
        self.assertEqual(res['zone'], 'Delhi NCR (Metro)')
        self.assertTrue(res['cod_available'])

    def test_invalid_pincode(self):
        res = check_pincode_serviceability("000000")
        self.assertFalse(res['success'])


class ShopRouteTests(TestCase):
    def test_guest_can_share_product_with_special_characters_in_name(self):
        product = Product.objects.create(
            name='Silk "Gold" & Rose',
            slug='silk-gold-rose',
            category=Category.objects.create(name='Sarees', slug='sarees'),
            base_price=Decimal('2500.00'),
            is_active=True,
        )
        response = self.client.get(product.get_absolute_url())
        self.assertContains(response, 'data-title="Silk &quot;Gold&quot; &amp; Rose"')
        self.assertContains(response, '@click="shareProduct($el.dataset.title)"', count=1)
        self.assertContains(response, 'Link copied')

    def test_shop_url_resolves_and_renders(self):
        client = Client()
        response = client.get('/en/shop/')
        self.assertEqual(response.status_code, 200)

    def test_shop_sale_filter_renders(self):
        client = Client()
        response = client.get('/en/shop/?sale=true')
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['is_sale'])

    def test_products_url_resolves(self):
        client = Client()
        response = client.get('/en/products/')
        self.assertEqual(response.status_code, 200)

