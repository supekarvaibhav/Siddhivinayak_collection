from django.urls import path
from . import views

app_name = 'delivery'

urlpatterns = [
    path('track/<int:order_id>/', views.track_order, name='track'),
    path('check-pincode/', views.check_pincode, name='check_pincode'),
]

