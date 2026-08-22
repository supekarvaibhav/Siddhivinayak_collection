from django.urls import path
from . import views

app_name = 'pages'

urlpatterns = [
    path('about/', views.about, name='about'),
    path('contact/', views.contact, name='contact'),
    path('privacy-policy/', views.privacy_policy, name='privacy_policy'),
    path('refund-policy/', views.refund_policy, name='refund_policy'),
    path('terms-of-service/', views.terms_of_service, name='terms_of_service'),
    path('shipping-policy/', views.shipping_policy, name='shipping_policy'),
]
