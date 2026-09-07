import logging
from celery import shared_task
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.conf import settings
from .models import Order

logger = logging.getLogger(__name__)

@shared_task
def send_order_confirmation_email(order_id):
    """
    Sends an order confirmation email asynchronously via Celery.
    """
    try:
        order = Order.objects.get(id=order_id)
        
        if not order.user or not order.user.email:
            logger.info(f"Order {order_id} has no associated email address. Skipping confirmation email.")
            return False

        subject = f"Order Confirmation - #{order.order_number}"
        
        # We can create a simple text and HTML version of the email.
        text_content = f"Hi {order.full_name},\n\nThank you for your order #{order.order_number} at Siddhivinayak Collection.\nYour total is ₹{order.final_amount}.\n\nWe will notify you once it ships."
        
        # Load the HTML template (we will create this next)
        html_content = render_to_string('emails/order_confirmation.html', {'order': order})
        
        msg = EmailMultiAlternatives(
            subject=subject,
            body=text_content,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[order.user.email]
        )
        msg.attach_alternative(html_content, "text/html")
        msg.send()
        
        logger.info(f"Order confirmation email sent successfully for order {order.order_number}")
        return True
        
    except Order.DoesNotExist:
        logger.error(f"Failed to send email. Order {order_id} does not exist.")
        return False
    except Exception as e:
        logger.error(f"Failed to send email for order {order_id}: {str(e)}")
        return False

@shared_task
def push_order_to_shiprocket(order_id):
    """
    Pushes an order to Shiprocket for fulfillment asynchronously via Celery.
    """
    try:
        order = Order.objects.get(id=order_id)
        from delivery.utils import create_shiprocket_order
        
        sr_order_id, sr_shipment_id = create_shiprocket_order(order)
        
        if sr_order_id and sr_shipment_id:
            order.shiprocket_order_id = str(sr_order_id)
            order.shiprocket_shipment_id = str(sr_shipment_id)
            order.save(update_fields=['shiprocket_order_id', 'shiprocket_shipment_id'])
            logger.info(f"Order {order.order_number} successfully pushed to Shiprocket.")
            return True
        else:
            logger.error(f"Failed to push order {order.order_number} to Shiprocket (API returned None).")
            return False
            
    except Order.DoesNotExist:
        logger.error(f"Failed to push to Shiprocket. Order {order_id} does not exist.")
        return False
    except Exception as e:
        logger.error(f"Failed to push order {order_id} to Shiprocket: {str(e)}")
        return False
