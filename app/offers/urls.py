from django.urls import path

app_name = 'offers'

# Offers don't need public URLs — banners are loaded on the homepage,
# coupons are applied via the orders app checkout flow.
urlpatterns = []
