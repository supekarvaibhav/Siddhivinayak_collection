from datetime import timedelta
from django.test import TestCase, RequestFactory
from django.utils import timezone
from offers.models import FlashSale, SaleLabel
from offers.context_processors import sale_labels


class FlashSaleModelTests(TestCase):
    def setUp(self):
        now = timezone.now()
        self.active_sale = FlashSale.objects.create(
            title="Diwali Grand Flash Sale",
            badge_text="⚡ DIWALI SPECIAL",
            headline="Flat 30% OFF on Festive Sarees",
            coupon_code="DIWALI30",
            theme=FlashSale.Theme.FESTIVE_ROSE,
            start_time=now - timedelta(hours=2),
            end_time=now + timedelta(hours=6),
            is_active=True,
            priority=10
        )
        self.upcoming_sale = FlashSale.objects.create(
            title="New Year Gala",
            headline="Flat 20% OFF",
            start_time=now + timedelta(days=2),
            end_time=now + timedelta(days=4),
            is_active=True,
            priority=5
        )
        self.expired_sale = FlashSale.objects.create(
            title="Past Autumn Sale",
            headline="Expired",
            start_time=now - timedelta(days=5),
            end_time=now - timedelta(days=2),
            is_active=True,
            priority=20
        )

    def test_status_properties(self):
        self.assertTrue(self.active_sale.is_live)
        self.assertFalse(self.active_sale.is_upcoming)
        self.assertFalse(self.active_sale.is_expired)
        self.assertGreater(self.active_sale.seconds_remaining, 0)

        self.assertFalse(self.upcoming_sale.is_live)
        self.assertTrue(self.upcoming_sale.is_upcoming)
        self.assertFalse(self.upcoming_sale.is_expired)

        self.assertFalse(self.expired_sale.is_live)
        self.assertFalse(self.expired_sale.is_upcoming)
        self.assertTrue(self.expired_sale.is_expired)
        self.assertEqual(self.expired_sale.seconds_remaining, 0)

    def test_current_active_manager(self):
        active = FlashSale.objects.current_active()
        self.assertEqual(active, self.active_sale)

    def test_theme_css_structure(self):
        for theme_key, _ in FlashSale.Theme.choices:
            sale = FlashSale(theme=theme_key)
            css = sale.theme_css
            self.assertIn('bg_gradient', css)
            self.assertIn('badge_bg', css)
            self.assertIn('badge_text', css)
            self.assertIn('pill_bg', css)
            self.assertIn('btn_bg', css)
            self.assertIn('btn_text', css)

    def test_context_processor_returns_active_sale(self):
        factory = RequestFactory()
        request = factory.get('/')
        ctx = sale_labels(request)
        self.assertIn('active_flash_sale', ctx)
        self.assertEqual(ctx['active_flash_sale'].id, self.active_sale.id)
