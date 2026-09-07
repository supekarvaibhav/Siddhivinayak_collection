from .models import Wishlist

def wishlist(request):
    """
    Injects `wishlist_product_ids` into the template context for authenticated users.
    This allows templates to efficiently check if a product is in the user's wishlist
    using `{% if product.id in wishlist_product_ids %}`.
    """
    if request.user.is_authenticated:
        # Fetch only the product_id to minimize memory and DB load
        ids = Wishlist.objects.filter(user=request.user).values_list('product_id', flat=True)
        return {'wishlist_product_ids': set(ids)}
    return {'wishlist_product_ids': set()}
