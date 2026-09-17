from .models import Category
from django.core.cache import cache
from django.db.models import Prefetch

def root_categories(request):
    """
    Injects `root_categories` into the template context for the mega menu.
    This fetches categories that have no parent, along with their children.
    """
    categories = cache.get('root_categories_menu')
    if categories is None:
        active_children_prefetch = Prefetch(
            'children',
            queryset=Category.objects.filter(is_active=True).order_by('name')
        )
        
        categories = list(Category.objects.filter(
            parent__isnull=True, 
            is_active=True
        ).prefetch_related(active_children_prefetch).order_by('name'))
        
        cache.set('root_categories_menu', categories, 300)
    
    return {'root_categories': categories}
