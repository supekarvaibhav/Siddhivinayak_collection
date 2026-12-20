import hashlib
import hmac
import json
import logging
from django.conf import settings
from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.db import transaction
from django.http import Http404, HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext_lazy as _
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from cart.cart import Cart
from orders.models import Order
from .services import finalize_payment
from .utils import create_razorpay_order, fetch_razorpay_payment, verify_payment_signature, verify_webhook_signature

logger = logging.getLogger(__name__)


def _payment_matches_order(payment, order, payment_id):
    return (
        payment.get('id') == payment_id
        and payment.get('order_id') == order.razorpay_order_id
        and payment.get('currency') == 'INR'
        and payment.get('amount') == int(order.final_amount * 100)
    )


def initiate_payment(request, order_id):
    customer = request.user if request.user.is_authenticated else None
    if customer is None and request.session.get('guest_order_id') != order_id:
        raise Http404

    with transaction.atomic():
        order = get_object_or_404(
            Order.objects.select_for_update(), pk=order_id, user=customer, status=Order.Status.PENDING
        )
        if not order.razorpay_order_id:
            try:
                rz_order = create_razorpay_order(order.final_amount, order.order_number)
                order.razorpay_order_id = rz_order['id']
            except Exception:
                logger.exception('Razorpay order creation failed for order %s.', order.order_number)
                messages.error(request, _('Payment initialization failed. Please try again.'))
                return redirect('orders:checkout')
            order.save(update_fields=['razorpay_order_id'])

    context = {
        'order': order,
        'razorpay_order_id': order.razorpay_order_id,
        'razorpay_key_id': settings.RAZORPAY_KEY_ID,
        'amount_paisa': int(order.final_amount * 100),
        'currency': 'INR',
        'store_name': 'Siddhivinayak Collection',
    }
    return render(request, 'payments/checkout.html', context)


@require_POST
def payment_callback(request):
    razorpay_order_id = (request.POST.get('razorpay_order_id') or '').strip()
    payment_id = (request.POST.get('razorpay_payment_id') or '').strip()
    signature = (request.POST.get('razorpay_signature') or '').strip()
    order_id = (request.POST.get('order_id') or '').strip()

    if not (razorpay_order_id and payment_id and signature):
        return HttpResponseBadRequest('Missing payment parameters.')

    if request.user.is_authenticated:
        orders = Order.objects.filter(user=request.user)
    else:
        orders = Order.objects.filter(user__isnull=True, pk=request.session.get('guest_order_id'))
    order = get_object_or_404(orders, razorpay_order_id=razorpay_order_id)
    if order_id and order_id != str(order.pk):
        return HttpResponseBadRequest('Invalid payment order reference.')

    if not verify_payment_signature(order.razorpay_order_id, payment_id, signature):
        return HttpResponseBadRequest('Payment verification failed.')

    # A signed webhook may have already recorded this capture.
    if order.status == Order.Status.PENDING or order.razorpay_payment_id != payment_id:
        payment = fetch_razorpay_payment(payment_id)
        if payment is not None:
            if not _payment_matches_order(payment, order, payment_id):
                logger.warning('Razorpay payment details differ for order %s.', order.order_number)
                return HttpResponseBadRequest('Payment details do not match this order.')
            if (
                payment.get('status') not in ('created', 'authorized', 'captured')
                or payment.get('amount_refunded')
                or (payment.get('status') == 'captured' and payment.get('captured') is False)
            ):
                return HttpResponseBadRequest('This payment cannot be used to confirm the order.')
        if payment is None or payment['status'] != 'captured':
            return render(request, 'payments/verification_pending.html', {
                'order': order, 'payment_id': payment_id, 'signature': signature,
            })

    with transaction.atomic():
        if not finalize_payment(order, payment_id):
            return HttpResponseBadRequest('This order cannot accept the payment confirmation.')
        # Only the first browser confirmation consumes the cart.
        if Order.objects.filter(pk=order.pk, razorpay_signature='').update(razorpay_signature=signature):
            Cart(request).clear()

    return redirect('orders:confirmation', order_id=order.id)


def _handle_paid_webhook(payload_data):
    """Apply the capture reported in a signed payment.captured or order.paid event."""
    payment = payload_data.get('payment', {}).get('entity', {})
    razorpay_order_id = payment.get('order_id')
    payment_id = payment.get('id')
    event_order_id = payload_data.get('order', {}).get('entity', {}).get('id')
    if not (payment_id and razorpay_order_id) or (event_order_id and event_order_id != razorpay_order_id):
        logger.warning('Webhook: Missing or conflicting payment references.')
        return

    order = Order.objects.filter(razorpay_order_id=razorpay_order_id).first()
    if not order:
        logger.error(f'Webhook: No order found for Razorpay order {razorpay_order_id}')
        return

    if (
        payment.get('status') != 'captured' or payment.get('captured') is False
        or payment.get('amount_refunded') or not _payment_matches_order(payment, order, payment_id)
    ):
        logger.warning('Webhook: Capture details differ for order %s.', order.order_number)
        return
    finalize_payment(order, payment_id, retry_shipping=True)


def _handle_failed_webhook(payload_data):
    """Log Razorpay payment.failed details for diagnostics without overwriting paid orders."""
    payment_entity = payload_data.get('payment', {}).get('entity', {})
    razorpay_order_id = (payment_entity.get('order_id') or '').strip()
    payment_id = (payment_entity.get('id') or '').strip()
    reason = payment_entity.get('error_description') or payment_entity.get('error_reason') or 'Unknown failure'
    logger.warning(
        f'Webhook: Payment failed for razorpay_order_id={razorpay_order_id}, '
        f'payment_id={payment_id}, reason={reason}'
    )


def _handle_refund_webhook(payload_data):
    """Mark an order refunded when a full refund finishes processing."""
    refund_entity = payload_data.get('refund', {}).get('entity', {})
    payment_id = (refund_entity.get('payment_id') or '').strip()
    refund_amount = refund_entity.get('amount') or 0
    if not payment_id:
        return

    order = Order.objects.filter(razorpay_payment_id=payment_id).first()
    if not order:
        logger.warning(f'Webhook: Refund event for unknown payment_id={payment_id}')
        return

    order_amount_paisa = int(order.final_amount * 100)
    if refund_amount >= order_amount_paisa and order.status != Order.Status.REFUNDED:
        order.status = Order.Status.REFUNDED
        order.save(update_fields=['status'])
        logger.info(f'Webhook: Order {order.order_number} marked as refunded.')
    else:
        logger.info(
            f'Webhook: Partial/already-recorded refund ({refund_amount} paisa) '
            f'received for order {order.order_number}.'
        )


def _handle_webhook_event(event, payload_data):
    """Dispatch verified Razorpay webhook events uniformly."""
    if event in ('payment.captured', 'order.paid'):
        _handle_paid_webhook(payload_data)
    elif event == 'payment.failed':
        _handle_failed_webhook(payload_data)
    elif event == 'refund.processed':
        _handle_refund_webhook(payload_data)
    else:
        logger.info(f'Webhook: Ignored unhandled Razorpay event "{event}".')


@csrf_exempt
@require_POST
def payment_webhook(request):
    try:
        webhook_secret = getattr(settings, 'RAZORPAY_WEBHOOK_SECRET', '')
        if not webhook_secret:
            logger.warning('Webhook received but RAZORPAY_WEBHOOK_SECRET is not configured. Rejecting.')
            return JsonResponse({'status': 'error', 'message': 'Webhook not configured'}, status=403)

        signature = request.headers.get('X-Razorpay-Signature')
        if not signature:
            logger.warning('Webhook received without X-Razorpay-Signature header.')
            return HttpResponseBadRequest('Missing signature header')

        try:
            raw_body = request.body.decode('utf-8')
        except UnicodeDecodeError:
            return HttpResponseBadRequest('Invalid payload encoding')

        if not verify_webhook_signature(raw_body, signature, webhook_secret):
            logger.warning('Webhook signature verification failed.')
            return HttpResponseBadRequest('Invalid signature')

        try:
            payload = json.loads(raw_body)
        except json.JSONDecodeError:
            return HttpResponseBadRequest('Invalid JSON payload')

        event = payload.get('event', '')
        payload_data = payload.get('payload') or {}
        _handle_webhook_event(event, payload_data)

        return JsonResponse({'status': 'ok', 'event': event}, status=200)

    except Exception as e:
        logger.error(f'Webhook error: {e}')
        return JsonResponse({'status': 'error'}, status=500)


def _mask_key_id(key_id):
    """Return a non-sensitive masked preview of the Razorpay Key ID."""
    if not key_id:
        return ''
    if len(key_id) <= 10:
        return f'{key_id[:4]}****'
    return f'{key_id[:9]}****{key_id[-4:]}'


@staff_member_required
def webhook_setup(request):
    """
    Staff-only Razorpay webhook configuration, diagnostics, and setup checklist page.
    Never exposes raw secrets.
    """
    key_id = getattr(settings, 'RAZORPAY_KEY_ID', '') or ''
    key_secret = getattr(settings, 'RAZORPAY_KEY_SECRET', '') or ''
    webhook_secret = getattr(settings, 'RAZORPAY_WEBHOOK_SECRET', '') or ''

    if key_id.startswith('rzp_live_'):
        razorpay_mode = 'Live'
    elif key_id.startswith('rzp_test_'):
        razorpay_mode = 'Test'
    elif key_id:
        razorpay_mode = 'Custom'
    else:
        razorpay_mode = 'Not Set'

    test_result = None
    if request.method == 'POST' and request.POST.get('action') == 'test_signature':
        if not webhook_secret:
            test_result = {
                'ok': False,
                'message': _('RAZORPAY_WEBHOOK_SECRET is empty. Add it to your .env file and restart the server.'),
            }
        else:
            sample_body = json.dumps({
                'event': 'payment.captured',
                'payload': {'payment': {'entity': {'id': 'pay_test_selfcheck', 'order_id': 'order_test_selfcheck'}}},
            })
            sample_sig = hmac.new(
                webhook_secret.encode('utf-8'),
                sample_body.encode('utf-8'),
                hashlib.sha256,
            ).hexdigest()
            verified = verify_webhook_signature(sample_body, sample_sig, webhook_secret)
            if verified:
                test_result = {
                    'ok': True,
                    'message': _('Signature verification self-test passed using the active RAZORPAY_WEBHOOK_SECRET.'),
                }
            else:
                test_result = {
                    'ok': False,
                    'message': _('Signature verification self-test failed. Check Razorpay SDK configuration.'),
                }

    host = request.get_host().split(':')[0].lower()
    is_local_host = host in ('localhost', '127.0.0.1', '0.0.0.0')
    is_https = request.is_secure()

    recent_orders = (
        Order.objects.exclude(razorpay_order_id='')
        .order_by('-created_at')[:10]
    )

    context = {
        'primary_webhook_url': request.build_absolute_uri('/payments/webhook/razorpay/'),
        'alt_webhook_url': request.build_absolute_uri('/payments/webhook/'),
        'key_id_configured': bool(key_id),
        'key_id_masked': _mask_key_id(key_id),
        'key_secret_configured': bool(key_secret),
        'webhook_secret_configured': bool(webhook_secret),
        'razorpay_mode': razorpay_mode,
        'all_keys_ready': bool(key_id and key_secret and webhook_secret),
        'is_local_host': is_local_host,
        'is_https': is_https,
        'test_result': test_result,
        'recent_orders': recent_orders,
        'supported_events': [
            {
                'name': 'payment.captured',
                'badge': _('Required'),
                'description': _('Marks the order Paid, increments coupon usage, sends confirmation email, and pushes to Shiprocket.'),
            },
            {
                'name': 'order.paid',
                'badge': _('Recommended'),
                'description': _('Backup confirmation event that idempotently finalizes paid orders.'),
            },
            {
                'name': 'payment.failed',
                'badge': _('Recommended'),
                'description': _('Logs failed payment diagnostics without closing the order so the customer can retry.'),
            },
            {
                'name': 'refund.processed',
                'badge': _('Optional'),
                'description': _('Automatically marks an order as Refunded when a full refund completes.'),
            },
        ],
    }
    return render(request, 'payments/webhook_setup.html', context)
