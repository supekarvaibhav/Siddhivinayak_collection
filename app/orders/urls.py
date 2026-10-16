from django.urls import path
from . import views

app_name = 'orders'

urlpatterns = [
    path('checkout/', views.checkout, name='checkout'),
    path('apply-coupon/', views.apply_coupon, name='apply_coupon'),
    path('remove-coupon/', views.remove_coupon, name='remove_coupon'),
    path('confirmation/<int:order_id>/', views.order_confirmation, name='confirmation'),
    path('order/<int:order_id>/', views.order_detail, name='detail'),
    path('order/<int:order_id>/invoice/', views.order_invoice, name='invoice'),
    path('order/<int:order_id>/packing-slip/', views.order_packing_slip, name='packing_slip'),
    path('order/<int:order_id>/cancel/', views.cancel_order, name='cancel'),
    path('order/<int:order_id>/return/', views.request_return, name='return_request'),
    path('history/', views.order_history, name='history'),
]

