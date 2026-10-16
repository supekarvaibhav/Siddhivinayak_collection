"""
Email notifications service for Siddhivinayak Collection.
Handles customer order confirmations, receipts, and admin new-order notifications.
"""
import logging
import threading
from email.utils import formataddr

from django.conf import settings
from django.core.mail import EmailMultiAlternatives, send_mail
from django.template.loader import render_to_string
from django.utils.translation import gettext as _

from django.utils import timezone

logger = logging.getLogger(__name__)


class EmailResult:
    """
    Transparent result object that behaves both as a boolean (True/False)
    and as an iterable tuple (success, message).
    Ensures 100% backwards compatibility with callers checking `if send_order_confirmation_email(...)`
    while enabling diagnostic consumers like Django admin to inspect the exact failure reason.
    """
    def __init__(self, success: bool, message: str):
        self.success = bool(success)
        self.message = str(message)

    def __bool__(self):
        return self.success

    def __iter__(self):
        return iter((self.success, self.message))

    def __repr__(self):
        return f"<EmailResult success={self.success} message='{self.message}'>"

    def __str__(self):
        return self.message


def _get_from_email():
    """Returns a properly formatted from_email with display name."""
    raw_from = (
        getattr(settings, 'DEFAULT_FROM_EMAIL', '') or
        getattr(settings, 'EMAIL_HOST_USER', '') or
        'svcollection23@gmail.com'
    )
    raw_from = raw_from.strip().strip("'").strip('"')
    if '<' in raw_from and '>' in raw_from:
        return raw_from
    return formataddr(('Siddhivinayak Collection', raw_from))


def send_order_confirmation_email(order_or_id, force_resend=False):
    """
    Sends order confirmation email with HTML & plain text invoice.
    Can be called synchronously or within async worker.
    Safe against missing emails, template errors, and Brevo relay rejections.
    Returns EmailResult(success: bool, message: str).
    """
    from .models import Order

    if isinstance(order_or_id, (int, str)):
        try:
            order = Order.objects.prefetch_related('items__product', 'items__variant').get(id=order_or_id)
        except Order.DoesNotExist:
            err_msg = f"Cannot send confirmation email: Order id={order_or_id} not found."
            logger.error(err_msg)
            return EmailResult(False, err_msg)
    else:
        order = order_or_id

    # Resolve recipient email address
    recipient = (order.customer_email or '').strip()
    if not recipient or '@' not in recipient:
        err_msg = (
            f"No valid customer email address found on order #{order.order_number}. "
            f"(order.email='{order.email or ''}', user.email='{getattr(order.user, 'email', '')}')."
        )
        logger.warning(err_msg)
        try:
            Order.objects.filter(id=order.id).update(
                email_delivery_status="Failed: Customer email address is missing/empty on order"
            )
            order.email_delivery_status = "Failed: Customer email address is missing/empty on order"
        except Exception:
            pass
        return EmailResult(False, err_msg)

    # Check idempotency — avoid duplicate emails unless force_resend is True
    if order.confirmation_email_sent and not force_resend:
        info_msg = f"Confirmation email already sent previously to {recipient}."
        logger.info(info_msg)
        return EmailResult(True, info_msg)

    # Guard: verify that the email backend is actually configured
    backend = getattr(settings, 'EMAIL_BACKEND', '')
    is_anymail_brevo = 'brevo' in backend.lower() or 'sendinblue' in backend.lower()

    if is_anymail_brevo:
        # Anymail Brevo REST API — check for API key
        anymail_cfg = getattr(settings, 'ANYMAIL', {})
        api_key = anymail_cfg.get('BREVO_API_KEY', '') or anymail_cfg.get('SENDINBLUE_API_KEY', '')
        if not api_key:
            err_msg = (
                "Brevo API key (BREVO_API_KEY) is not configured in Railway Variables. "
                "Go to app.brevo.com → Profile → SMTP & API → API Keys → generate a v3 key, "
                "then add it as BREVO_API_KEY in your Railway environment variables."
            )
            logger.error(f"[Order #{order.order_number}] {err_msg}")
            try:
                Order.objects.filter(id=order.id).update(
                    email_delivery_status="Failed: BREVO_API_KEY not set in Railway Variables"
                )
                order.email_delivery_status = "Failed: BREVO_API_KEY not set in Railway Variables"
            except Exception:
                pass
            return EmailResult(False, err_msg)
    else:
        # SMTP fallback — check for SMTP credentials
        host_user = getattr(settings, 'EMAIL_HOST_USER', '')
        host_password = getattr(settings, 'EMAIL_HOST_PASSWORD', '')
        if not host_user or not host_password:
            err_msg = (
                "Email is not configured: BREVO_API_KEY not found (needed for Brevo REST API on Railway). "
                "Add BREVO_API_KEY to Railway Variables — get it from app.brevo.com → SMTP & API → API Keys."
            )
            logger.error(f"[Order #{order.order_number}] {err_msg}")
            try:
                Order.objects.filter(id=order.id).update(
                    email_delivery_status="Failed: Email backend credentials not configured"
                )
                order.email_delivery_status = "Failed: Email backend credentials not configured"
            except Exception:
                pass
            return EmailResult(False, err_msg)

    from_email = _get_from_email()
    support_email = getattr(settings, 'ADMIN_EMAIL', 'svcollection23@gmail.com')

    # Subject line based on order status
    if order.status == Order.Status.PAID:
        subject = f"Order Confirmed #{order.order_number} - Payment Successful | Siddhivinayak Collection"
    elif order.status == Order.Status.PENDING:
        subject = f"Order Received #{order.order_number} | Siddhivinayak Collection"
    else:
        subject = f"Order #{order.order_number} Update ({order.get_status_display()}) | Siddhivinayak Collection"

    # Context for template
    context = {
        'order': order,
        'support_email': support_email,
        'store_name': 'Siddhivinayak Collection',
    }

    try:
        html_content = render_to_string('emails/order_confirmation.html', context)
    except Exception as template_err:
        logger.exception(f"Error rendering order confirmation template for #{order.order_number}: {template_err}")
        html_content = ""

    # Plain text alternative
    items_lines = []
    for item in order.items.all():
        variant_desc = f" ({item.variant_info})" if item.variant_info else ""
        items_lines.append(f"  • {item.product_name}{variant_desc} x {item.quantity} - ₹{item.total_price}")
    items_block = "\n".join(items_lines) if items_lines else "  • (No item details)"

    text_body = (
        f"Hi {order.full_name},\n\n"
        f"Thank you for shopping with Siddhivinayak Collection!\n\n"
        f"Order Number: #{order.order_number}\n"
        f"Order Status: {order.get_status_display()}\n"
        f"Order Date: {order.created_at.strftime('%d %b %Y, %I:%M %p')}\n\n"
        f"Order Items:\n{items_block}\n\n"
        f"Subtotal: ₹{order.total_amount}\n"
        f"Discount: ₹{order.discount_amount}\n"
        f"Shipping: ₹{order.shipping_amount}\n"
        f"Total Amount: ₹{order.final_amount}\n\n"
        f"Shipping Address:\n"
        f"  {order.full_name}\n"
        f"  {order.full_address}\n"
        f"  Phone: {order.phone}\n\n"
        f"We will notify you with live courier tracking details as soon as your parcel ships.\n\n"
        f"If you have any questions, feel free to reply to this email or reach us at {support_email}.\n\n"
        f"Warm regards,\n"
        f"Siddhivinayak Collection"
    )

    try:
        msg = EmailMultiAlternatives(
            subject=subject,
            body=text_body,
            from_email=from_email,
            to=[recipient],
            reply_to=[support_email],
        )
        if html_content:
            msg.attach_alternative(html_content, "text/html")

        msg.send(fail_silently=False)

        now_str = timezone.now().strftime('%d %b %Y, %I:%M %p')
        status_note = f"Sent to {recipient} on {now_str}"

        # Mark confirmation email as sent in DB
        Order.objects.filter(id=order.id).update(
            confirmation_email_sent=True,
            email_delivery_status=status_note,
        )
        order.confirmation_email_sent = True
        order.email_delivery_status = status_note

        logger.info(
            f"Successfully sent order confirmation email for #{order.order_number} to {recipient} "
            f"via {from_email}"
        )

        # Send copy / alert to store admin
        send_admin_order_notification(order)

        return EmailResult(True, f"Successfully delivered confirmation email to {recipient}.")

    except Exception as exc:
        exc_type = type(exc).__name__
        exc_detail = str(exc).strip()
        err_msg = f"{exc_type}: {exc_detail}"
        logger.exception(
            f"CRITICAL: Failed to send order confirmation email for order #{order.order_number} "
            f"to {recipient}: {err_msg}"
        )
        try:
            fail_note = f"Failed: {err_msg[:240]}"
            Order.objects.filter(id=order.id).update(
                email_delivery_status=fail_note
            )
            order.email_delivery_status = fail_note
        except Exception:
            pass
        return EmailResult(False, f"SMTP Error sending to {recipient}: {err_msg}")


def send_admin_order_notification(order):
    """
    Sends an immediate notification to the store administrator
    whenever an order is placed or confirmed.
    """
    admin_email = getattr(settings, 'ADMIN_EMAIL', 'svcollection23@gmail.com')
    from_email = _get_from_email()

    subject = f"[New Order Alert] #{order.order_number} - ₹{order.final_amount} ({order.get_status_display()})"
    message = (
        f"A new order has been received on Siddhivinayak Collection!\n\n"
        f"Order Number: #{order.order_number}\n"
        f"Status: {order.get_status_display()}\n"
        f"Total Amount: ₹{order.final_amount}\n\n"
        f"Customer Details:\n"
        f"  Name: {order.full_name}\n"
        f"  Email: {order.customer_email}\n"
        f"  Phone: {order.phone}\n"
        f"  Delivery: {order.full_address}\n\n"
        f"Razorpay Payment ID: {order.razorpay_payment_id or 'Pending'}\n"
        f"Razorpay Order ID: {order.razorpay_order_id or 'Pending'}\n\n"
        f"You can review and fulfill this order from the store admin dashboard."
    )

    try:
        send_mail(
            subject=subject,
            message=message,
            from_email=from_email,
            recipient_list=[admin_email],
            fail_silently=True,
        )
    except Exception as e:
        logger.warning(f"Admin order notification failed for #{order.order_number}: {e}")


def send_order_confirmation_email_async(order_id, force_resend=False):
    """
    Dispatches order confirmation email in a background thread
    with clean database connection lifecycle to prevent connection leaks.
    """
    import sys
    if 'test' in sys.argv:
        return None

    def _worker():
        from django.db import connections
        try:
            send_order_confirmation_email(order_id, force_resend=force_resend)
        except Exception as err:
            logger.exception(f"Async email worker encountered error for order_id={order_id}: {err}")
        finally:
            connections.close_all()

    thread = threading.Thread(target=_worker, name=f"email-order-{order_id}", daemon=False)
    thread.start()
    return thread
