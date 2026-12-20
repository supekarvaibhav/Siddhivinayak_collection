"""
Razorpay payment utilities.
Isolates all Razorpay SDK calls so they're easy to update/test.
"""
import logging

import razorpay
from requests.exceptions import RequestException
from django.conf import settings

logger = logging.getLogger(__name__)


def get_razorpay_client():
    """Return an authenticated Razorpay client."""
    return razorpay.Client(
        auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET)
    )


def create_razorpay_order(amount_inr, receipt):
    """
    Create a Razorpay order.
    amount_inr: Decimal amount in INR (e.g. 1299.00)
    receipt: our internal order number (e.g. 'SC-20260820-A1B2')
    Returns the Razorpay order dict.
    """
    client = get_razorpay_client()
    # Razorpay expects amount in paisa (1 INR = 100 paisa)
    amount_paisa = int(amount_inr * 100)
    data = {
        'amount': amount_paisa,
        'currency': 'INR',
        'receipt': receipt,
        'payment_capture': 1,  # Auto-capture
    }
    return client.order.create(data=data, timeout=10)


def fetch_razorpay_payment(payment_id):
    """Read the payment status from Razorpay. A failed lookup can be retried."""
    try:
        payment = get_razorpay_client().payment.fetch(payment_id, timeout=10)
        return payment if isinstance(payment, dict) else None
    except (RequestException, razorpay.errors.BadRequestError, razorpay.errors.GatewayError,
            razorpay.errors.ServerError, ValueError):
        logger.warning('Razorpay payment lookup is unavailable.')
        return None


def verify_payment_signature(razorpay_order_id, payment_id, signature):
    """
    Verify the payment signature returned by Razorpay checkout.js.
    Returns True if valid, False otherwise.
    """
    if not settings.RAZORPAY_KEY_SECRET or not signature.isascii():
        return False
    client = get_razorpay_client()
    params = {
        'razorpay_order_id': razorpay_order_id,
        'razorpay_payment_id': payment_id,
        'razorpay_signature': signature,
    }
    try:
        client.utility.verify_payment_signature(params)
        return True
    except razorpay.errors.SignatureVerificationError:
        return False


def verify_webhook_signature(body_text, signature, webhook_secret):
    """
    Verify Razorpay webhook HMAC-SHA256 signature against the raw request body.
    Returns True if valid, False otherwise.
    """
    if not body_text or not signature or not webhook_secret:
        return False
    client = get_razorpay_client()
    try:
        client.utility.verify_webhook_signature(body_text, signature, webhook_secret)
        return True
    except razorpay.errors.SignatureVerificationError:
        return False
