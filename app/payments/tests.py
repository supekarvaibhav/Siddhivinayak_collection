import hashlib
import hmac
import json
from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from cart.models import CartItem
from catalog.models import Category, Product, ProductVariant
from offers.models import Coupon
from orders.models import Order
from payments.services import finalize_payment

User = get_user_model()

TEST_STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
}

TEST_WEBHOOK_SECRET = 'whsec_test_secret_123456'
TEST_KEY_ID = 'rzp_test_1234567890abcd'
TEST_KEY_SECRET = 'super_secret_key_value_999'


def _sign_payload(body_str, secret=TEST_WEBHOOK_SECRET):
    return hmac.new(
        secret.encode('utf-8'),
        body_str.encode('utf-8'),
        hashlib.sha256,
    ).hexdigest()


@override_settings(
    DEBUG=True,
    STORAGES=TEST_STORAGES,
    RAZORPAY_KEY_ID=TEST_KEY_ID,
    RAZORPAY_KEY_SECRET=TEST_KEY_SECRET,
    RAZORPAY_WEBHOOK_SECRET=TEST_WEBHOOK_SECRET,
)
class PaymentCallbackTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.customer = User.objects.create_user(username='buyer', email='buyer@example.com')
        category = Category.objects.create(name='Shirts', slug='shirts')
        product = Product.objects.create(
            name='Test shirt', slug='test-shirt', category=category, base_price=Decimal('1100.25')
        )
        variant = ProductVariant.objects.create(
            product=product, size='M', color='Red', sku='TEST-M', stock=3
        )
        cls.cart_item = CartItem.objects.create(
            user=cls.customer, variant=variant, price=product.base_price, quantity=1
        )
        cls.order = Order.objects.create(
            user=cls.customer, total_amount=product.base_price, final_amount=product.base_price,
            razorpay_order_id='order_checkout_fixture',
        )

    def setUp(self):
        self.client.force_login(self.customer)
        self.url = reverse('payments:callback')
        self.payment = {
            'id': 'pay_checkout_fixture', 'order_id': self.order.razorpay_order_id,
            'amount': 110025, 'currency': 'INR', 'status': 'captured', 'captured': True,
        }
        self.form = {
            'order_id': str(self.order.pk),
            'razorpay_order_id': self.order.razorpay_order_id,
            'razorpay_payment_id': self.payment['id'],
            'razorpay_signature': _sign_payload(
                f"{self.order.razorpay_order_id}|{self.payment['id']}", TEST_KEY_SECRET
            ),
        }
        self.fetch = self.enterContext(patch('payments.views.fetch_razorpay_payment'))
        self.fetch.return_value = self.payment
        self.email = self.enterContext(patch('orders.emails.send_order_confirmation_email_async'))
        self.dispatch = self.enterContext(patch('payments.services.trigger_shiprocket_push_async'))

    def post_callback(self, form=None):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(self.url, self.form if form is None else form)

    def assert_order_pending(self):
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.PENDING)
        self.assertTrue(CartItem.objects.filter(pk=self.cart_item.pk).exists())
        self.email.assert_not_called()
        self.dispatch.assert_not_called()

    @patch('payments.views.create_razorpay_order')
    def test_reopening_checkout_reuses_the_original_gateway_order(self, create_order):
        self.order.razorpay_order_id = ''
        self.order.save(update_fields=['razorpay_order_id'])
        create_order.return_value = {'id': self.payment['order_id']}
        url = reverse('payments:initiate', args=[self.order.pk])
        for _ in range(2):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.context['razorpay_order_id'], self.payment['order_id'])
        create_order.assert_called_once_with(self.order.final_amount, self.order.order_number)

    def test_captured_payment_and_repeated_callback_fulfill_once(self):
        response = self.post_callback()
        self.assertRedirects(
            response, reverse('orders:confirmation', args=[self.order.pk]),
            fetch_redirect_response=False,
        )
        self.fetch.assert_called_once_with(self.payment['id'])
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.PAID)
        self.assertEqual(self.order.razorpay_payment_id, self.payment['id'])
        self.assertEqual(self.order.razorpay_signature, self.form['razorpay_signature'])
        self.assertFalse(CartItem.objects.filter(pk=self.cart_item.pk).exists())
        next_item = CartItem.objects.create(
            user=self.customer, variant=self.cart_item.variant, price=self.cart_item.price
        )
        self.assertRedirects(
            self.post_callback(), reverse('orders:confirmation', args=[self.order.pk]),
            fetch_redirect_response=False,
        )
        self.assertTrue(CartItem.objects.filter(pk=next_item.pk).exists())
        self.email.assert_called_once_with(self.order.id)
        self.dispatch.assert_called_once_with(self.order.id)

    def post_capture(self, event='payment.captured'):
        body = json.dumps({
            'event': event,
            'payload': {
                'payment': {'entity': self.payment},
                'order': {'entity': {'id': self.payment['order_id']}},
            },
        })
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(
                '/payments/webhook/razorpay/', data=body, content_type='application/json',
                HTTP_X_RAZORPAY_SIGNATURE=_sign_payload(body),
            )
        self.assertEqual(response.status_code, 200)

    def test_webhook_first_then_callback_fulfills_once(self):
        self.post_capture()
        self.fetch.return_value = None
        self.assertRedirects(
            self.post_callback(), reverse('orders:confirmation', args=[self.order.pk]),
            fetch_redirect_response=False,
        )
        self.fetch.assert_not_called()
        self.email.assert_called_once_with(self.order.id)
        self.dispatch.assert_called_once_with(self.order.id)

    def test_late_capture_after_cancellation_only_records_refund_reference(self):
        Order.objects.filter(pk=self.order.pk).update(status=Order.Status.CANCELLED)
        self.post_capture()
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.CANCELLED)
        self.assertEqual(self.order.razorpay_payment_id, self.payment['id'])
        self.email.assert_not_called()
        self.dispatch.assert_not_called()

    def test_repeated_capture_preserves_order_progress_and_counts_coupon_once(self):
        now = timezone.now()
        coupon = Coupon.objects.create(
            code='SAVE10', discount_value=10, valid_from=now, valid_to=now + timedelta(days=1),
        )
        Order.objects.filter(pk=self.order.pk).update(coupon=coupon)
        self.post_capture()
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.PAID)
        coupon.refresh_from_db()
        self.assertEqual(coupon.times_used, 1)
        self.email.assert_called_once_with(self.order.pk)
        self.dispatch.assert_called_once_with(self.order.pk)
        self.email.reset_mock()
        self.dispatch.reset_mock()

        for status in Order.Status:
            if status == Order.Status.PENDING:
                continue
            with self.subTest(status=status):
                Order.objects.filter(pk=self.order.pk).update(
                    status=status, shiprocket_order_id='sr_123' if status == Order.Status.PAID else '',
                )
                self.post_capture('order.paid')
                self.post_capture('payment.captured')
                self.order.refresh_from_db()
                coupon.refresh_from_db()
                self.assertEqual(self.order.status, status)
                self.assertEqual(self.order.razorpay_payment_id, self.payment['id'])
                self.assertEqual(coupon.times_used, 1)
                self.email.assert_not_called()
                self.dispatch.assert_not_called()

    def test_finalization_rechecks_status_under_lock_after_order_changes(self):
        # The callback loaded a pending order before another worker shipped it.
        Order.objects.filter(pk=self.order.pk).update(
            status=Order.Status.SHIPPED, razorpay_payment_id=self.payment['id'],
        )
        with self.captureOnCommitCallbacks(execute=True):
            finalize_payment(self.order, self.payment['id'], retry_shipping=True)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.SHIPPED)
        self.email.assert_not_called()
        self.dispatch.assert_not_called()

    def test_webhook_with_different_capture_amount_keeps_order_pending(self):
        body = json.dumps({
            'event': 'payment.captured',
            'payload': {'payment': {'entity': dict(self.payment, amount=110024)}},
        })
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(
                '/payments/webhook/razorpay/', data=body, content_type='application/json',
                HTTP_X_RAZORPAY_SIGNATURE=_sign_payload(body),
            )
        self.assert_order_pending()
        self.assertEqual(self.order.razorpay_payment_id, '')

    def test_authorization_and_temporary_provider_outage_keep_cart(self):
        for result in (dict(self.payment, status='authorized', captured=False), None):
            with self.subTest(result=result):
                self.fetch.return_value = result
                response = self.post_callback()
                self.assertTemplateUsed(response, 'payments/verification_pending.html')
                self.assertContains(response, self.order.order_number)
                self.assertContains(response, 'Check payment status')
                self.assertContains(response, f'action="{self.url}"')
                for name, value in self.form.items():
                    self.assertContains(response, f'name="{name}" value="{value}"')
                self.assert_order_pending()

    def test_provider_record_must_match_order_and_amount(self):
        for fields in ({'amount': 110024}, {'currency': 'USD'}, {'order_id': 'order_other'},
                       {'id': 'pay_other'}):
            with self.subTest(fields=fields):
                self.fetch.return_value = {**self.payment, **fields}
                self.assertEqual(self.post_callback().status_code, 400)
                self.assert_order_pending()
                self.assertEqual(self.order.razorpay_payment_id, '')

    def test_incomplete_or_unverified_checkout_data_is_rejected_locally(self):
        for fields in ({'razorpay_signature': ''}, {'razorpay_signature': 'invalid'},
                       {'razorpay_payment_id': ''}, {'razorpay_order_id': 'order_other'}):
            with self.subTest(fields=fields):
                response = self.post_callback({**self.form, **fields})
                self.assertIn(response.status_code, (400, 404))
                self.fetch.assert_not_called()
                self.assert_order_pending()
                self.assertEqual(self.order.razorpay_payment_id, '')
                self.assertEqual(self.order.razorpay_signature, '')
                self.assertEqual(self.order.razorpay_order_id, self.payment['order_id'])

    def test_get_and_other_customers_are_rejected_before_fetch(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)
        other = User.objects.create_user(username='other', email='other@example.com')
        self.client.force_login(other)
        self.assertIn(self.post_callback().status_code, (400, 404))
        self.fetch.assert_not_called()
        self.assert_order_pending()

    def test_guest_checkout_requires_the_original_session(self):
        self.order.user = None
        self.order.save(update_fields=['user'])
        self.client.logout()
        self.assertIn(self.post_callback().status_code, (400, 404))
        self.fetch.assert_not_called()
        session = self.client.session
        session['guest_order_id'] = self.order.pk
        session.save()
        self.assertRedirects(
            self.post_callback(), reverse('orders:confirmation', args=[self.order.pk]),
            fetch_redirect_response=False,
        )
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.PAID)


@override_settings(
    DEBUG=True,
    STORAGES=TEST_STORAGES,
    RAZORPAY_KEY_ID=TEST_KEY_ID,
    RAZORPAY_KEY_SECRET=TEST_KEY_SECRET,
    RAZORPAY_WEBHOOK_SECRET=TEST_WEBHOOK_SECRET,
)
class RazorpayWebhookTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.order = Order.objects.create(
            full_name='Vaibhav Test',
            email='vaibhav@example.com',
            phone='9876543210',
            address_line_1='Shop 4, Laxmi Complex',
            city='Latur',
            state='Maharashtra',
            pincode='413512',
            total_amount=Decimal('1500.00'),
            final_amount=Decimal('1500.00'),
            razorpay_order_id='order_RzpTest001',
        )

    def test_webhook_rejects_get_requests(self):
        response = self.client.get('/payments/webhook/razorpay/')
        self.assertEqual(response.status_code, 405)

    @override_settings(RAZORPAY_WEBHOOK_SECRET='')
    def test_webhook_rejects_when_secret_not_configured(self):
        body = json.dumps({'event': 'payment.captured', 'payload': {}})
        response = self.client.post(
            '/payments/webhook/razorpay/',
            data=body,
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 403)

    def test_webhook_rejects_missing_signature_header(self):
        body = json.dumps({'event': 'payment.captured', 'payload': {}})
        response = self.client.post(
            '/payments/webhook/razorpay/',
            data=body,
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 400)

    def test_webhook_rejects_invalid_signature(self):
        body = json.dumps({'event': 'payment.captured', 'payload': {}})
        response = self.client.post(
            '/payments/webhook/razorpay/',
            data=body,
            content_type='application/json',
            HTTP_X_RAZORPAY_SIGNATURE='invalid_sig',
        )
        self.assertEqual(response.status_code, 400)

    @patch('payments.services.trigger_shiprocket_push_async')
    @patch('orders.emails.send_order_confirmation_email_async')
    def test_payment_captured_marks_order_paid_and_triggers_shiprocket(
        self, mock_email, mock_shiprocket
    ):
        payload = {
            'event': 'payment.captured',
            'payload': {
                'payment': {
                    'entity': {
                        'id': 'pay_RzpTest001',
                        'order_id': 'order_RzpTest001',
                        'amount': 150000,
                        'currency': 'INR',
                        'status': 'captured',
                        'captured': True,
                    }
                }
            },
        }
        body = json.dumps(payload)
        sig = _sign_payload(body)

        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(
                '/payments/webhook/razorpay/',
                data=body,
                content_type='application/json',
                HTTP_X_RAZORPAY_SIGNATURE=sig,
            )
        self.assertEqual(response.status_code, 200)

        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.PAID)
        self.assertEqual(self.order.razorpay_payment_id, 'pay_RzpTest001')
        mock_shiprocket.assert_called_once_with(self.order.id)

    @patch('payments.services.trigger_shiprocket_push_async')
    @patch('orders.emails.send_order_confirmation_email_async')
    def test_root_webhook_url_handles_order_paid(self, mock_email, mock_shiprocket):
        payload = {
            'event': 'order.paid',
            'payload': {
                'order': {'entity': {'id': 'order_RzpTest001'}},
                'payment': {'entity': {
                    'id': 'pay_RzpOrderPaid002', 'order_id': 'order_RzpTest001',
                    'amount': 150000, 'currency': 'INR', 'status': 'captured', 'captured': True,
                }},
            },
        }
        body = json.dumps(payload)
        sig = _sign_payload(body)

        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(
                '/payments/webhook/',
                data=body,
                content_type='application/json',
                HTTP_X_RAZORPAY_SIGNATURE=sig,
            )
        self.assertEqual(response.status_code, 200)

        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.PAID)
        self.assertEqual(self.order.razorpay_payment_id, 'pay_RzpOrderPaid002')
        mock_shiprocket.assert_called_once_with(self.order.id)

    def test_payment_failed_keeps_order_pending(self):
        payload = {
            'event': 'payment.failed',
            'payload': {
                'payment': {
                    'entity': {
                        'id': 'pay_Failed001',
                        'order_id': 'order_RzpTest001',
                        'error_description': 'Insufficient funds',
                    }
                }
            },
        }
        body = json.dumps(payload)
        sig = _sign_payload(body)

        response = self.client.post(
            '/payments/webhook/razorpay/',
            data=body,
            content_type='application/json',
            HTTP_X_RAZORPAY_SIGNATURE=sig,
        )
        self.assertEqual(response.status_code, 200)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.PENDING)

    def test_refund_processed_full_vs_partial(self):
        self.order.status = Order.Status.PAID
        self.order.razorpay_payment_id = 'pay_RefundTest001'
        self.order.save(update_fields=['status', 'razorpay_payment_id'])

        # Partial refund should not mark whole order REFUNDED
        partial_payload = {
            'event': 'refund.processed',
            'payload': {
                'refund': {
                    'entity': {
                        'payment_id': 'pay_RefundTest001',
                        'amount': 50000,
                    }
                }
            },
        }
        partial_body = json.dumps(partial_payload)
        res_partial = self.client.post(
            '/payments/webhook/razorpay/',
            data=partial_body,
            content_type='application/json',
            HTTP_X_RAZORPAY_SIGNATURE=_sign_payload(partial_body),
        )
        self.assertEqual(res_partial.status_code, 200)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.PAID)

        # Full refund should mark order REFUNDED
        full_payload = {
            'event': 'refund.processed',
            'payload': {
                'refund': {
                    'entity': {
                        'payment_id': 'pay_RefundTest001',
                        'amount': 150000,
                    }
                }
            },
        }
        full_body = json.dumps(full_payload)
        res_full = self.client.post(
            '/payments/webhook/razorpay/',
            data=full_body,
            content_type='application/json',
            HTTP_X_RAZORPAY_SIGNATURE=_sign_payload(full_body),
        )
        self.assertEqual(res_full.status_code, 200)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.REFUNDED)


@override_settings(
    DEBUG=True,
    STORAGES=TEST_STORAGES,
    RAZORPAY_KEY_ID=TEST_KEY_ID,
    RAZORPAY_KEY_SECRET=TEST_KEY_SECRET,
    RAZORPAY_WEBHOOK_SECRET=TEST_WEBHOOK_SECRET,
)
class WebhookSetupPageTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.customer = User.objects.create_user(
            username='customer1', email='c1@example.com', password='Password123!'
        )
        self.staff_user = User.objects.create_user(
            username='staff1',
            email='staff1@example.com',
            password='Password123!',
            is_staff=True,
        )
        self.setup_url = reverse('payments:webhook_setup')

    def test_anonymous_and_non_staff_cannot_access(self):
        anon_res = self.client.get(self.setup_url)
        self.assertEqual(anon_res.status_code, 302)

        self.client.force_login(self.customer)
        cust_res = self.client.get(self.setup_url)
        self.assertEqual(cust_res.status_code, 302)

    def test_staff_can_view_setup_page_without_leaking_secrets(self):
        self.client.force_login(self.staff_user)
        response = self.client.get(self.setup_url)
        self.assertEqual(response.status_code, 200)

        html = response.content.decode('utf-8')
        self.assertIn('/payments/webhook/razorpay/', html)
        self.assertIn('rzp_test_****abcd', html)
        self.assertNotIn(TEST_KEY_SECRET, html)
        self.assertNotIn(TEST_WEBHOOK_SECRET, html)

    def test_staff_signature_self_test_post(self):
        self.client.force_login(self.staff_user)
        response = self.client.post(self.setup_url, {'action': 'test_signature'})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['test_result']['ok'])

    @override_settings(RAZORPAY_WEBHOOK_SECRET='')
    def test_staff_signature_self_test_reports_missing_secret(self):
        self.client.force_login(self.staff_user)
        response = self.client.post(self.setup_url, {'action': 'test_signature'})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.context['test_result']['ok'])
