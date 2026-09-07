from .models import SaleLabel


def sale_labels(request):
    """Make active sale labels available in every template as {{ sale_labels }}."""
    return {'sale_labels': SaleLabel.objects.active()}
