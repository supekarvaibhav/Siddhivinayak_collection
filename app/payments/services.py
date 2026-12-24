import logging
import threading
from functools import partial

from django.conf import settings
from django.db import connections, transaction
from django.db.models import F

logger = logging.getLogger(__name__)


@transaction.atomic
def finalize_payment(order, payment_id, *, retry_shipping=False):
    """Apply a verified capture to its stored order and start fulfillment after commit."""
    from orders.emails import send_order_confirmation_email_async
    from orders.models import Order

    current = Order.objects.select_for_update().get(pk=order.pk)
    if (
        not payment_id or not order.razorpay_order_id
        or current.razorpay_order_id != order.razorpay_order_id
        or current.final_amount != order.final_amount
    ):
        return False
    if current.razorpay_payment_id and current.razorpay_payment_id != payment_id:
        logger.warning('Conflicting payment reference for order %s.', current.order_number)
        return False

    if current.status == Order.Status.CANCELLED and not current.razorpay_payment_id:
        # A verified late capture still needs a reference for refund reconciliation.
        current.razorpay_payment_id = payment_id
        current.save(update_fields=['razorpay_payment_id'])
        logger.warning('Captured payment requires review for cancelled order %s.', current.order_number)
        return False
    if current.status != Order.Status.PENDING:
        # Acknowledge an existing capture without repeating the payment transition.
        if current.razorpay_payment_id != payment_id:
            return False
        if current.status == Order.Status.PAID and retry_shipping and not current.shiprocket_order_id:
            transaction.on_commit(partial(trigger_shiprocket_push_async, current.pk), robust=True)
        return current.status in (
            Order.Status.PAID, Order.Status.CONFIRMED, Order.Status.PROCESSING,
            Order.Status.SHIPPED, Order.Status.DELIVERED,
        )

    current.razorpay_payment_id = payment_id
    current.status = Order.Status.PAID
    current.save(update_fields=['razorpay_payment_id', 'status'])
    if current.coupon_id:
        current.coupon.times_used = F('times_used') + 1
        current.coupon.save(update_fields=['times_used'])
    transaction.on_commit(partial(send_order_confirmation_email_async, current.pk), robust=True)
    if not current.shiprocket_order_id:
        transaction.on_commit(partial(trigger_shiprocket_push_async, current.pk), robust=True)
    return True


def trigger_shiprocket_push_async(order_id):
    """
    Push a paid order to Shiprocket in a background thread if not already pushed.
    Skips silently when Shiprocket credentials are not configured.
    """
    if not (getattr(settings, 'SHIPROCKET_EMAIL', '') and getattr(settings, 'SHIPROCKET_PASSWORD', '')):
        return None

    def _push():
        from orders.models import Order as _Order
        from delivery.utils import create_shiprocket_order

        try:
            # Callback and webhook workers may overlap before Shiprocket replies.
            with transaction.atomic():
                _order = _Order.objects.select_for_update().get(pk=order_id)
                if _order.shiprocket_order_id or _order.status not in (
                    _Order.Status.PAID, _Order.Status.CONFIRMED, _Order.Status.PROCESSING
                ):
                    return
                sr_order_id, sr_shipment_id = create_shiprocket_order(_order)
                if sr_order_id:
                    _order.shiprocket_order_id = str(sr_order_id)
                    _order.shiprocket_shipment_id = str(sr_shipment_id or '')
                    _order.save(update_fields=['shiprocket_order_id', 'shiprocket_shipment_id'])
                    logger.info(f'Shiprocket order created for {_order.order_number}: {sr_order_id}')
        except Exception as e:
            logger.error(f'Shiprocket background push failed for order {order_id}: {e}')
        finally:
            connections.close_all()

    thread = threading.Thread(target=_push, daemon=True)
    thread.start()
    return thread

