"""
Root URL configuration for Siddhivinayak Collection.

Uses i18n_patterns so every URL is prefixed with /en/ or /mr/.
"""
from django.contrib import admin
from django.urls import path, include
from django.http import HttpResponse

def health_check(request):
    return HttpResponse('OK')

from django.conf import settings
from django.conf.urls.static import static
from django.conf.urls.i18n import i18n_patterns

# Admin site branding
admin.site.site_header = settings.ADMIN_SITE_HEADER
admin.site.site_title = settings.ADMIN_SITE_TITLE
admin.site.index_title = settings.ADMIN_INDEX_TITLE

# Non-i18n URLs (webhooks, API endpoints that shouldn't have language prefix)
urlpatterns = [
    path('health/', health_check),
    path('payments/webhook/', include('payments.webhook_urls')),
    path('auth/', include('allauth.urls')),
    path('i18n/', include('django.conf.urls.i18n')),
]

# i18n-prefixed URLs (/en/... and /mr/...)
urlpatterns += i18n_patterns(
    path('admin/', admin.site.urls),
    path('accounts/', include('accounts.urls')),
    path('cart/', include('cart.urls')),
    path('orders/', include('orders.urls')),
    path('payments/', include('payments.urls')),
    path('delivery/', include('delivery.urls')),
    path('offers/', include('offers.urls')),
    path('', include('pages.urls')),
    path('', include('catalog.urls')),
    prefix_default_language=True,
)

# Serve media files in development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

