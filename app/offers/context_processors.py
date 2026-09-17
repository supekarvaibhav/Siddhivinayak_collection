from .models import SaleLabel
from django.core.cache import cache

def sale_labels(request):
    """Make active sale labels available in every template as {{ sale_labels }}."""
    labels = cache.get('active_sale_labels')
    if labels is None:
        labels = list(SaleLabel.objects.active())
        cache.set('active_sale_labels', labels, 300)
    return {'sale_labels': labels}
