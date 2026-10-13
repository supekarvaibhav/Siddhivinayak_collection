from django.shortcuts import render, get_object_or_404
from django.db.models import Q, Min, Max
from django.core.paginator import Paginator
from django.utils.translation import gettext_lazy as _
from .models import Category, Product, Brand, ProductVariant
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

    # Category-specific product picks for homepage sections
    mens_products = cache.get('home_mens')
    if mens_products is None:
        mens_products = list(Product.objects.filter(
            is_active=True, category__slug='mens'
        ).select_related('category').prefetch_related('images', 'variants')[:8])
        cache.set('home_mens', mens_products, 300)

    womens_products = cache.get('home_womens')
    if womens_products is None:
        womens_products = list(Product.objects.filter(
            is_active=True, category__slug='womens'
        ).select_related('category').prefetch_related('images', 'variants')[:8])
        cache.set('home_womens', womens_products, 300)

    return render(request, 'home.html', {
        'banners': banners,
        'featured_products': featured,
        'new_arrivals': new_arrivals,
        'instagram_posts': instagram_posts,
        'mens_products': mens_products,
        'womens_products': womens_products,
    })


def apply_filters(request, products):
    """Applies dynamic sidebar filters (size, color, brand, categories) to a product queryset."""
    sizes = request.GET.getlist('size')
    if sizes:
        products = products.filter(variants__size__in=sizes, variants__stock__gt=0).distinct()

    colors = request.GET.getlist('color')
    if colors:
        products = products.filter(variants__color__in=colors, variants__stock__gt=0).distinct()

    brands = request.GET.getlist('brand')
    if brands:
        products = products.filter(brand__slug__in=brands)

    ideal_fors = request.GET.getlist('ideal_for')
    if ideal_fors:
        products = products.filter(Q(category__slug__in=ideal_fors) | Q(category__parent__slug__in=ideal_fors))

    cats = request.GET.getlist('category')
    if cats:
        products = products.filter(category__slug__in=cats)

    min_price = request.GET.get('min_price')
    max_price = request.GET.get('max_price')
    if min_price:
        products = products.filter(base_price__gte=min_price)
    if max_price:
        products = products.filter(base_price__lte=max_price)

    sort = request.GET.get('sort', 'newest')
    if sort == 'price_low':
        products = products.order_by('base_price')
    elif sort == 'price_high':
        products = products.order_by('-base_price')
    elif sort == 'name':
        products = products.order_by('name')
    else:
        products = products.order_by('-created_at')

    return products, sort

def get_filter_context(request, base_queryset=None):
    """Returns standard context for rendering sidebar filters based on available products."""
    if base_queryset is None:
        base_queryset = Product.objects.filter(is_active=True)
    
    return {
        'filter_brands': Brand.objects.filter(products__in=base_queryset).distinct().order_by('name'),
        'filter_colors': ProductVariant.objects.filter(product__in=base_queryset).exclude(color='').values_list('color', flat=True).distinct().order_by('color'),
        'filter_sizes': ProductVariant.objects.filter(product__in=base_queryset).exclude(size='').values_list('size', flat=True).distinct().order_by('size'),
        'filter_ideal_fors': Category.objects.filter(parent__isnull=True, is_active=True),
        'filter_categories': Category.objects.filter(parent__isnull=False, is_active=True),
        'selected_sizes': request.GET.getlist('size'),
        'selected_colors': request.GET.getlist('color'),
        'selected_brands': request.GET.getlist('brand'),
        'selected_ideal_fors': request.GET.getlist('ideal_for'),
        'selected_categories': request.GET.getlist('category'),
    }

def category_view(request, slug):
    """Category listing page with filters and pagination."""
    category = get_object_or_404(
        Category.objects.select_related('parent__parent__parent'),
        slug=slug, is_active=True
    )
    base_products = category.get_all_products()
    products = base_products.select_related(
        'category'
    ).prefetch_related('images', 'variants')

    products, sort = apply_filters(request, products)

    paginator = Paginator(products, 12)
    page = request.GET.get('page')
    products_page = paginator.get_page(page)

    context = {
        'category': category,
        'products': products_page,
        'current_sort': sort,
        'ancestors': category.ancestors,
    }
    context.update(get_filter_context(request, base_queryset=base_products))
    return render(request, 'catalog/category.html', context)


def product_detail(request, slug):
    """Full product detail page."""
    from django.templatetags.static import static
    from catalog.templatetags.cloudinary_extras import cloudinary_url as cld_url

    product = get_object_or_404(
        Product.objects.select_related('category', 'brand').prefetch_related(
            'images', 'videos', 'variants', 'specifications__category'
        ),
        slug=slug, is_active=True
    )
    related = Product.objects.filter(
        category=product.category, is_active=True
    ).exclude(pk=product.pk).select_related(
        'category'
    ).prefetch_related('images', 'variants')[:4]

    # Build color-tagged image data for the gallery switcher
    color_images_data = []
    for img in product.images.all():
        try:
            full_url = cld_url(img.image.url, 'full')
            thumb_url = cld_url(img.image.url, 'thumbnail')
        except Exception:
            full_url = img.image.url
            thumb_url = img.image.url
        color_images_data.append({
            'full': full_url,
            'thumb': thumb_url,
            'color': img.color or '',
        })

    # Check if user has wishlisted this product
    is_wishlisted = False
    if request.user.is_authenticated:
        is_wishlisted = request.user.wishlist.filter(product=product).exists()

    return render(request, 'catalog/product_detail.html', {
        'product': product,
        'related_products': related,
        'is_wishlisted': is_wishlisted,
        'color_images_data': color_images_data,
    })


def search_view(request):
    """Search products by name, description, or SKU. Shows all if no query."""
    query = request.GET.get('q', '').strip()
    
    if query:
        base_products = Product.objects.filter(
            Q(name__icontains=query) |
            Q(description__icontains=query) |
            Q(variants__sku__icontains=query),
            is_active=True
        ).distinct()
    else:
        if request.headers.get('HX-Request') and not any(k in request.GET for k in ['size', 'color', 'brand', 'ideal_for', 'category', 'min_price', 'max_price', 'sort']):
            base_products = Product.objects.none()
        else:
            base_products = Product.objects.filter(is_active=True)
            
    products = base_products.select_related('category').prefetch_related('images', 'variants')
    products, sort = apply_filters(request, products)

    # HTMX live search — return lightweight partial with limited results (only if purely searching, not filtering)
    if request.headers.get('HX-Request') and query and not any(k in request.GET for k in ['size', 'color', 'brand', 'ideal_for', 'category', 'min_price', 'max_price', 'sort']):
        return render(request, 'catalog/_search_results.html', {
            'query': query,
            'products': products[:5],
        })

    paginator = Paginator(products, 12)
    page = request.GET.get('page')
    products_page = paginator.get_page(page)

    context = {
        'query': query,
        'products': products_page,
        'current_sort': sort,
    }
    context.update(get_filter_context(request, base_queryset=base_products))
    return render(request, 'catalog/search.html', context)


from django.core.exceptions import PermissionDenied
def ratelimited_error(request, exception=None):
    from django.shortcuts import render
    return render(request, '429.html', status=429)

