from django.urls import path
from . import views

app_name = 'payments'

urlpatterns = [
    path('pay/<int:order_id>/', views.initiate_payment, name='initiate'),
    path('callback/', views.payment_callback, name='callback'),
    path('webhook/', views.payment_webhook, name='webhook'),
]
