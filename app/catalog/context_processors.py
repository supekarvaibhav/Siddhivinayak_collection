from .models import Category

def root_categories(request):
    """
    Injects `root_categories` into the template context for the mega menu.
    This fetches categories that have no parent, along with their children.
    """
    # Fetch active root categories and prefetch their active children to avoid N+1 queries
    from django.db.models import Prefetch
    
    active_children_prefetch = Prefetch(
        'children',
        queryset=Category.objects.filter(is_active=True).order_by('name')
    )
    
    categories = Category.objects.filter(
        parent__isnull=True, 
        is_active=True
    ).prefetch_related(active_children_prefetch).order_by('name')
    
    return {'root_categories': categories}
