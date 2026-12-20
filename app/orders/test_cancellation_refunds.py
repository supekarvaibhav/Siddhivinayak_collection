import hmac
import json
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from orders.models import Order


WEBHOOK_SECRET = 'synthetic-cancellation-refund-secret'


@override_settings(
    RAZORPAY_WEBHOOK_SECRET=WEBHOOK_SECRET,
    STORAGES={
        'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
        'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
    },
)
class CancellationRefundTests(TestCase):
    def setUp(self):
        users = get_user_model().objects
        self.buyer = users.create_user(username='test-shopper', email='shopper@example.test')
        staff = users.create_user(username='test-staff', is_staff=True, is_superuser=True)
        self.client.force_login(self.buyer)
        self.staff_client = Client()
        self.staff_client.force_login(staff)
        self.order = self.create_order(Order.Status.PAID, 'pay_test_cancellation')
        self.detail_url = reverse('orders:detail', args=[self.order.pk])
        response = self.client.post(
            reverse('orders:cancel', args=[self.order.pk]),
            {'cancellation_reason': 'Changed my mind'},
        )
        self.assertRedirects(response, self.detail_url)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.CANCELLED)

    def create_order(self, status, payment_id=''):
        return Order.objects.create(
            user=self.buyer, status=status, razorpay_payment_id=payment_id,
            full_name='Test Shopper', email=self.buyer.email, phone='0000000000',
            address_line_1='1 Test Road', city='Example City', state='Maharashtra',
            pincode='411001', total_amount=Decimal('250.00'), final_amount=Decimal('250.00'),
        )

    def refund_queue(self):
        response = self.staff_client.get(
            reverse('admin:orders_order_changelist'), {'refund_review': 'pending'},
        )
        self.assertEqual(response.status_code, 200)
        return list(response.context['cl'].result_list)

    def test_paid_cancellation_is_visible_to_buyer_and_staff(self):
        self.create_order(Order.Status.PENDING)
        self.create_order(Order.Status.CANCELLED)
        self.create_order(Order.Status.REFUNDED, 'pay_test_already_refunded')
        self.create_order(Order.Status.PAID, 'pay_test_active')

        self.assertContains(self.client.get(self.detail_url), 'Refund pending')
        self.assertEqual(self.refund_queue(), [self.order])

    def test_full_refund_webhook_closes_cancellation_review(self):
        body = json.dumps({
            'event': 'refund.processed',
            'payload': {'refund': {'entity': {
                'id': 'rfnd_test_full',
                'payment_id': self.order.razorpay_payment_id,
                'amount': 25000,
                'currency': 'INR',
                'status': 'processed',
            }}},
        }).encode()
        signature = hmac.digest(WEBHOOK_SECRET.encode(), body, 'sha256').hex()
        response = Client().post(
            reverse('razorpay_webhook'), data=body, content_type='application/json',
            HTTP_X_RAZORPAY_SIGNATURE=signature,
        )

        self.assertEqual(response.status_code, 200)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.REFUNDED)
        self.assertEqual(self.refund_queue(), [])
        detail = self.client.get(self.detail_url)
        self.assertContains(detail, 'Refunded')
        self.assertNotContains(detail, 'Refund pending')
