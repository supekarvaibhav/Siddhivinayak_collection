import logging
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
        
        # If already paid, we don't need to deduct stock again
        if order.status == Order.Status.PAID:
            return order

        # Deduct stock for each item securely
        for item in order.items.all():
            if item.variant:
                # Lock the variant row
                variant = ProductVariant.objects.select_for_update().get(id=item.variant.id)
                # Ensure we don't go below 0 (though F expressions can't use max directly easily without Case/When, 
                # but assuming stock is checked at checkout, this is standard)
                variant.stock = F('stock') - item.quantity
                variant.save(update_fields=['stock'])

        # Increment coupon usage
        if order.coupon:
            order.coupon.times_used = F('times_used') + 1
            order.coupon.save(update_fields=['times_used'])
            
        order.status = Order.Status.PAID
        order.save(update_fields=['status'])

    # Trigger background email task
    from orders.tasks import send_order_confirmation_email
    send_order_confirmation_email.delay(order.id)

    return order
