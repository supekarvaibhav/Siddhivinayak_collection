from django.shortcuts import render
from django.utils.translation import gettext_lazy as _

from .models import AboutPageImage

def about(request):
    store_images = AboutPageImage.objects.filter(is_active=True).order_by('display_order')
    return render(request, 'pages/about.html', {'store_images': store_images})


import logging
from django.core.mail import send_mail
from django.conf import settings
from django.contrib import messages
from email.utils import formataddr

logger = logging.getLogger(__name__)

def contact(request):
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        email = request.POST.get('email', '').strip()
        phone = request.POST.get('phone', '').strip()
        subject = request.POST.get('subject', '').strip() or 'Customer Inquiry'
        message = request.POST.get('message', '').strip()

        admin_email = getattr(settings, 'ADMIN_EMAIL', 'svcollection23@gmail.com')
        raw_from = getattr(settings, 'DEFAULT_FROM_EMAIL', 'svcollection23@gmail.com')
        from_email = formataddr(('Siddhivinayak Collection', raw_from)) if '<' not in raw_from else raw_from

        full_message = (
            f"New Contact Form Inquiry received:\n\n"
            f"Name: {name}\n"
            f"Email: {email}\n"
            f"Phone: {phone}\n"
            f"Subject: {subject}\n\n"
            f"Message:\n{message}"
        )
        
        try:
            # Send inquiry to admin
            send_mail(
                subject=f"[Contact Inquiry] {subject} - from {name}",
                message=full_message,
                from_email=from_email,
                recipient_list=[admin_email],
                fail_silently=False,
            )

            # Send acknowledgement copy to customer if valid email provided
            if email and '@' in email:
                ack_message = (
                    f"Hi {name},\n\n"
                    f"Thank you for contacting Siddhivinayak Collection!\n\n"
                    f"We have received your message regarding '{subject}'. "
                    f"Our customer care team will review it and reply as soon as possible.\n\n"
                    f"Warm regards,\n"
                    f"Siddhivinayak Collection Team\n"
                    f"https://siddhivinayakcollection.in"
                )
                try:
                    send_mail(
                        subject=f"We received your message: {subject}",
                        message=ack_message,
                        from_email=from_email,
                        recipient_list=[email],
                        fail_silently=True,
                    )
                except Exception as ack_err:
                    logger.warning(f"Failed to send contact ack to {email}: {ack_err}")

            messages.success(request, _('Thank you! Your message has been sent successfully. We will get back to you soon.'))
        except Exception as e:
            logger.exception(f"Failed to send contact form email: {e}")
            messages.error(request, _('Sorry, there was an error sending your message. Please try again later.'))

    return render(request, 'pages/contact.html')


def privacy_policy(request):
    return render(request, 'pages/privacy_policy.html')


def refund_policy(request):
    return render(request, 'pages/refund_policy.html')


def terms_of_service(request):
    return render(request, 'pages/terms_of_service.html')


def shipping_policy(request):
    return render(request, 'pages/shipping_policy.html')
