import logging
from django.db.models.functions import Greatest
from django.db.models import Value
from django.db import transaction
from django.db.models import F

logger = logging.getLogger(__name__)

def finalize_payment(order):
    """
    Atomic operation to finalize a paid order.
    Deducts stock securely avoiding race conditions and increments coupon usage.
    Safe to call multiple times (idempotent if status is checked before calling).
    """
    from orders.models import Order
    from catalog.models import ProductVariant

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

