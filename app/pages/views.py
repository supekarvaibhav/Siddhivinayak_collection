from django.shortcuts import render
from django.utils.translation import gettext_lazy as _

from .models import AboutPageImage

def about(request):
    store_images = AboutPageImage.objects.filter(is_active=True).order_by('display_order')
    return render(request, 'pages/about.html', {'store_images': store_images})


from django.core.mail import send_mail
from django.conf import settings
from django.contrib import messages

def contact(request):
    if request.method == 'POST':
        name = request.POST.get('name')
        email = request.POST.get('email')
        phone = request.POST.get('phone')
        subject = request.POST.get('subject')
        message = request.POST.get('message')

        full_message = f"Name: {name}\nEmail: {email}\nPhone: {phone}\nSubject: {subject}\n\nMessage:\n{message}"
        
        try:
            send_mail(
                subject=f"Contact Form Inquiry: {subject}",
                message=full_message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[settings.DEFAULT_FROM_EMAIL],
                fail_silently=False,
            )
            messages.success(request, _('Thank you! Your message has been sent successfully. We will get back to you soon.'))
        except Exception as e:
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
