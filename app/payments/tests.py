import hashlib
import hmac
import json
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from orders.models import Order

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

    @patch('payments.views.trigger_shiprocket_push_async')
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
        self.assertEqual(self.order.status, Order.Status.PAID)
        self.assertEqual(self.order.razorpay_payment_id, 'pay_RzpTest001')
        mock_shiprocket.assert_called_once_with(self.order.id)

    @patch('payments.views.trigger_shiprocket_push_async')
    @patch('orders.emails.send_order_confirmation_email_async')
    def test_root_webhook_url_handles_order_paid(self, mock_email, mock_shiprocket):
        payload = {
            'event': 'order.paid',
            'payload': {
                'order': {'entity': {'id': 'order_RzpTest001'}},
                'payment': {'entity': {'id': 'pay_RzpOrderPaid002'}},
            },
        }
        body = json.dumps(payload)
        sig = _sign_payload(body)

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
