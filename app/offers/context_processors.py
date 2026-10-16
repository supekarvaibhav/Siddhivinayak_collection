from .models import SaleLabel, FlashSale
from django.core.cache import cache

def sale_labels(request):
    """
    Make active sale labels and the currently active festive flash sale
    available across all templates.
    """
    labels = cache.get('active_sale_labels')
    if labels is None:
        labels = list(SaleLabel.objects.active())
        cache.set('active_sale_labels', labels, 300)

    flash_sale = cache.get('active_flash_sale')
    if flash_sale is None:
        flash_sale = FlashSale.objects.current_active()
        # Cache for 60 seconds (also auto-invalidated on save/delete)
        cache.set('active_flash_sale', flash_sale, 60)

    return {
        'sale_labels': labels,
        'global_sale_labels': labels,
        'active_flash_sale': flash_sale,
    }
