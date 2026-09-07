from django.shortcuts import render
from django.utils.translation import gettext_lazy as _

from .models import AboutPageImage

def about(request):
    store_images = AboutPageImage.objects.filter(is_active=True).order_by('display_order')
    return render(request, 'pages/about.html', {'store_images': store_images})


def contact(request):
    return render(request, 'pages/contact.html')


def privacy_policy(request):
    return render(request, 'pages/privacy_policy.html')


def refund_policy(request):
    return render(request, 'pages/refund_policy.html')


def terms_of_service(request):
    return render(request, 'pages/terms_of_service.html')


def shipping_policy(request):
    return render(request, 'pages/shipping_policy.html')
