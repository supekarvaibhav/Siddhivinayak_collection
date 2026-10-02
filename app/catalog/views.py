from django.shortcuts import render, get_object_or_404
from django.db.models import Q, Min, Max
from django.core.paginator import Paginator
from django.utils.translation import gettext_lazy as _
from .models import Category, Product
from offers.models import Banner, InstagramPost


from django.core.cache import cache

def home(request):
    """Homepage: banners, featured products, new arrivals, category highlights."""
    banners = cache.get('home_banners')
    if banners is None:
        banners = list(Banner.objects.active())
        cache.set('home_banners', banners, 300)

    featured = cache.get('home_featured')
    if featured is None:
        featured = list(Product.objects.filter(
            is_active=True, is_featured=True
        ).select_related('category').prefetch_related('images', 'variants')[:8])
        cache.set('home_featured', featured, 300)

    new_arrivals = cache.get('home_new_arrivals')
    if new_arrivals is None:
        new_arrivals = list(Product.objects.filter(
            is_active=True, is_new_arrival=True
        ).select_related('category').prefetch_related('images', 'variants')[:8])
        cache.set('home_new_arrivals', new_arrivals, 300)

    instagram_posts = cache.get('home_instagram_posts')
    if instagram_posts is None:
        instagram_posts = list(InstagramPost.objects.filter(is_active=True).order_by('display_order', '-created_at')[:6])
        cache.set('home_instagram_posts', instagram_posts, 300)

    return render(request, 'home.html', {
        'banners': banners,
        'featured_products': featured,
        'new_arrivals': new_arrivals,
        'instagram_posts': instagram_posts,
    })


def category_view(request, slug):
    """Category listing page with filters and pagination."""
    category = get_object_or_404(Category, slug=slug, is_active=True)
    products = category.get_all_products().select_related(
        'category'
    ).prefetch_related('images', 'variants')

    # Sub-categories for sidebar navigation
    subcategories = category.children.filter(is_active=True)

    # ── Filters ──
    # Size filter
    size = request.GET.get('size')
    if size:
        products = products.filter(variants__size=size, variants__stock__gt=0).distinct()

    # Color filter
    color = request.GET.get('color')
    if color:
        products = products.filter(variants__color__iexact=color, variants__stock__gt=0).distinct()

    # Price range filter
    min_price = request.GET.get('min_price')
    max_price = request.GET.get('max_price')
    if min_price:
        products = products.filter(base_price__gte=min_price)
    if max_price:
        products = products.filter(base_price__lte=max_price)

    # Sort
    sort = request.GET.get('sort', 'newest')
    if sort == 'price_low':
        products = products.order_by('base_price')
    elif sort == 'price_high':
        products = products.order_by('-base_price')
    elif sort == 'name':
        products = products.order_by('name')
    else:  # newest
        products = products.order_by('-created_at')

    # Pagination
    paginator = Paginator(products, 12)
    page = request.GET.get('page')
    products_page = paginator.get_page(page)

    return render(request, 'catalog/category.html', {
        'category': category,
        'subcategories': subcategories,
        'products': products_page,
        'current_sort': sort,
        'ancestors': category.ancestors,
    })


def product_detail(request, slug):
    """Full product detail page."""
    product = get_object_or_404(
        Product.objects.select_related('category').prefetch_related(
            'images', 'videos', 'variants'
        ),
        slug=slug, is_active=True
    )
    related = Product.objects.filter(
        category=product.category, is_active=True
    ).exclude(pk=product.pk).select_related(
        'category'
    ).prefetch_related('images', 'variants')[:4]

    # Check if user has wishlisted this product
    is_wishlisted = False
    if request.user.is_authenticated:
        is_wishlisted = request.user.wishlist.filter(product=product).exists()

    return render(request, 'catalog/product_detail.html', {
        'product': product,
        'related_products': related,
        'is_wishlisted': is_wishlisted,
    })


def search_view(request):
    """Search products by name, description, or SKU. Shows all if no query."""
    query = request.GET.get('q', '').strip()
    
    if query:
        products = Product.objects.filter(
            Q(name__icontains=query) |
            Q(description__icontains=query) |
            Q(variants__sku__icontains=query),
            is_active=True
        ).distinct().select_related('category').prefetch_related('images', 'variants')
    else:
        # If HTMX dropdown asks for empty search, return nothing
        if request.headers.get('HX-Request'):
            products = Product.objects.none()
        else:
            # "Shop All" mode -> Show all active products
            products = Product.objects.filter(is_active=True).select_related('category').prefetch_related('images', 'variants')

    # Price range filter
    min_price = request.GET.get('min_price')
    max_price = request.GET.get('max_price')
    if min_price:
        products = products.filter(base_price__gte=min_price)
    if max_price:
        products = products.filter(base_price__lte=max_price)

    # Sorting Logic
    sort = request.GET.get('sort', 'newest')
    if sort == 'price_low':
        products = products.order_by('base_price')
    elif sort == 'price_high':
        products = products.order_by('-base_price')
    elif sort == 'name':
        products = products.order_by('name')
    else:
        products = products.order_by('-created_at')

    # HTMX live search — return lightweight partial with limited results
    if request.headers.get('HX-Request'):
        return render(request, 'catalog/_search_results.html', {
            'query': query,
            'products': products[:5],
        })

    paginator = Paginator(products, 12)
    page = request.GET.get('page')
    products_page = paginator.get_page(page)

    return render(request, 'catalog/search.html', {
        'query': query,
        'products': products_page,
        'current_sort': sort,
    })

