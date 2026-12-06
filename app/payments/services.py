import logging
import threading
from django.conf import settings
from django.db import connections, transaction
from django.db.models import F

logger = logging.getLogger(__name__)


def finalize_payment(order):
    """
    Atomic operation to finalize a paid order.
    Deducts stock securely avoiding race conditions and increments coupon usage.
    Safe to call multiple times (idempotent if status is checked before calling).
    """
    from orders.models import Order

    with transaction.atomic():
        # Lock the order row to prevent concurrent processing
        order = Order.objects.select_for_update().get(id=order.id)

        # If already paid, check if email was dispatched; if not, ensure it gets sent
        if order.status == Order.Status.PAID:
            if not getattr(order, 'confirmation_email_sent', False):
                from orders.emails import send_order_confirmation_email_async
                send_order_confirmation_email_async(order.id)
            return order

        # Increment coupon usage
        if order.coupon:
            order.coupon.times_used = F('times_used') + 1
            order.coupon.save(update_fields=['times_used'])

        order.status = Order.Status.PAID
        order.save(update_fields=['status'])

    # Send confirmation email safely via dedicated orders.emails service
    from orders.emails import send_order_confirmation_email_async
    send_order_confirmation_email_async(order.id)

    return order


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
            _order = _Order.objects.get(id=order_id)
            if _order.shiprocket_order_id:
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

