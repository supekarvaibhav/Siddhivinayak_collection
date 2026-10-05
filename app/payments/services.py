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
        
        # If already paid, we don't need to deduct stock again
        if order.status == Order.Status.PAID:
            return order

        # Deduct stock for each item securely
        for item in order.items.all():
            if item.variant:
                # Lock the variant row
                variant = ProductVariant.objects.select_for_update().get(id=item.variant.id)
                # Ensure we don't go below 0
                variant.stock = Greatest(F('stock') - item.quantity, Value(0))
                variant.save(update_fields=['stock'])

        # Increment coupon usage
        if order.coupon:
            order.coupon.times_used = F('times_used') + 1
            order.coupon.save(update_fields=['times_used'])
            
        order.status = Order.Status.PAID
        order.save(update_fields=['status'])

    # Send confirmation email in a background thread — does not block the response
    import threading

    def _send_confirmation_email(order_id):
        from orders.models import Order as _Order
        from django.core.mail import EmailMultiAlternatives
        from django.template.loader import render_to_string
        from django.conf import settings as _settings
        try:
            _order = _Order.objects.get(id=order_id)
            if _order.user and _order.user.email:
                subject = f"Order Confirmation - #{_order.order_number}"
                text_content = (
                    f"Hi {_order.full_name},\n\n"
                    f"Thank you for your order #{_order.order_number} at Siddhivinayak Collection.\n"
                    f"Your total is ₹{_order.final_amount}.\n\n"
                    f"We will notify you once it ships."
                )
                html_content = render_to_string('emails/order_confirmation.html', {'order': _order})
                msg = EmailMultiAlternatives(
                    subject=subject,
                    body=text_content,
                    from_email=_settings.DEFAULT_FROM_EMAIL,
                    to=[_order.user.email]
                )
                msg.attach_alternative(html_content, "text/html")
                msg.send()
                logger.info(f"Order confirmation email sent for {_order.order_number}")
        except Exception as e:
            logger.error(f"Failed to send confirmation email for order_id={order_id}: {e}")

    threading.Thread(target=_send_confirmation_email, args=(order.id,), daemon=True).start()

    return order
