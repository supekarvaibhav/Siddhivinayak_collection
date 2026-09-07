# Webhook URL — not inside i18n_patterns (no language prefix needed)
from django.urls import path
from . import views

urlpatterns = [
    path('razorpay/', views.payment_webhook, name='razorpay_webhook'),
]
