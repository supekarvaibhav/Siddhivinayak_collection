from django.core.cache import cache
from django.core.paginator import Paginator
from django.db.models import Avg, Count, Q, Min, Max
from django.shortcuts import render, get_object_or_404
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from .models import Category, Product, Brand, ProductVariant, ProductReview
from offers.models import Banner


HOME_CATEGORIES = (
    (_("Women's"), "womens", ("womens",)),
    (_("Men's"), "mens", ("mens",)),
    (_("Kids"), "kids", ("kids",)),
    (_("Sarees"), "saree", ("saree", "sarees", "womens-sarees")),
    (_("Shirting & Suiting"), "shirting_suiting", ("shirting-suiting",)),
)


def _home_categories():
    # Some catalogues list sarees under women's wear instead of a root category.
    slugs = {slug for _, _, aliases in HOME_CATEGORIES for slug in aliases}
    active = set(Category.objects.filter(is_active=True, slug__in=slugs).values_list('slug', flat=True))
    for label, image, aliases in HOME_CATEGORIES:
        slug = next((s for s in aliases if s in active), None)
        url = reverse('catalog:category', args=[slug]) if slug else reverse('catalog:shop')
        yield label, f'images/home/{image}.webp', url


def _home_products(key, **filters):
    products = cache.get(key)
    if products is None:
        products = list(Product.objects.filter(
            is_active=True, **filters
        ).select_related('category', 'brand').prefetch_related('images')[:8])
        cache.set(key, products, 300)
    return products


def home(request):
    banners = cache.get('home_banners')
    if banners is None:
        banners = list(Banner.objects.active())
        cache.set('home_banners', banners, 300)

    collections = {
        'new_arrivals': _home_products('home_new_arrivals', is_new_arrival=True),
        'mens_products': _home_products('home_mens', category__slug='mens'),
        'womens_products': _home_products('home_womens', category__slug='womens'),
        'featured_products': _home_products('home_featured', is_featured=True),
    }
    # One live review summary query for all cards and their quick views.
    products = [product for items in collections.values() for product in items]
    reviews = ProductReview.objects.filter(
        product_id__in={p.pk for p in products}, is_approved=True,
    ).values('product_id').annotate(review_count=Count('pk'), average_rating=Avg('rating'))
    ratings = {row['product_id']: row for row in reviews}
    for product in products:
        product.home_rating = ratings.get(product.pk, {'review_count': 0})

    return render(request, 'home.html', {
        'banners': banners, 'home_categories': list(_home_categories()), **collections,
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

    # Sale / Deals filter (?sale=true)
    if request.GET.get('sale') in ['true', '1']:
        from django.utils import timezone
        now = timezone.now()
        sale_qs = products.filter(
            sale_price__isnull=False,
            sale_price__gt=0
        ).filter(
            Q(sale_start__isnull=True) | Q(sale_start__lte=now),
            Q(sale_end__isnull=True) | Q(sale_end__gte=now),
        )
        if sale_qs.exists():
            products = sale_qs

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
    """Full product detail page with reviews and recently viewed."""
    from django.templatetags.static import static
    from catalog.templatetags.cloudinary_extras import cloudinary_url as cld_url
    from orders.models import OrderItem

    product = get_object_or_404(
        Product.objects.select_related('category', 'brand').prefetch_related(
            'images', 'videos', 'variants', 'specifications__category', 'reviews__user'
        ),
        slug=slug, is_active=True
    )
    related = Product.objects.filter(
        category=product.category, is_active=True
    ).exclude(pk=product.pk).select_related(
        'category'
    ).prefetch_related('images', 'variants')[:4]

    # Track recently viewed products in session
    recently_viewed_ids = request.session.get('recently_viewed_products', [])
    if product.id in recently_viewed_ids:
        recently_viewed_ids.remove(product.id)
    recently_viewed_ids.insert(0, product.id)
    request.session['recently_viewed_products'] = recently_viewed_ids[:9]

    # Fetch recently viewed products excluding current product
    other_recent_ids = [pid for pid in recently_viewed_ids if pid != product.id][:4]
    recently_viewed = []
    if other_recent_ids:
        recent_dict = {
            p.id: p for p in Product.objects.filter(
                id__in=other_recent_ids, is_active=True
            ).select_related('category').prefetch_related('images', 'variants')
        }
        recently_viewed = [recent_dict[pid] for pid in other_recent_ids if pid in recent_dict]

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

    # Check if user has wishlisted this product and if they purchased it
    is_wishlisted = False
    has_purchased = False
    if request.user.is_authenticated:
        is_wishlisted = request.user.wishlist.filter(product=product).exists()
        has_purchased = OrderItem.objects.filter(
            order__user=request.user,
            order__status__in=['paid', 'processing', 'shipped', 'delivered'],
            product=product
        ).exists()

    reviews = product.approved_reviews.order_by('-created_at')

    return render(request, 'catalog/product_detail.html', {
        'product': product,
        'related_products': related,
        'recently_viewed': recently_viewed,
        'is_wishlisted': is_wishlisted,
        'has_purchased': has_purchased,
        'color_images_data': color_images_data,
        'reviews': reviews,
    })


from django.views.decorators.http import require_POST
from django.contrib import messages

@require_POST
def add_review(request, product_id):
    """Submit a customer review for a product."""
    from orders.models import OrderItem
    from django.shortcuts import redirect

    product = get_object_or_404(Product, id=product_id, is_active=True)

    customer_name = request.POST.get('customer_name', '').strip()
    if not customer_name and request.user.is_authenticated:
        customer_name = request.user.get_full_name() or request.user.username

    if not customer_name:
        customer_name = _('Customer')

    try:
        rating = int(request.POST.get('rating', 5))
        rating = max(1, min(5, rating))
    except (ValueError, TypeError):
        rating = 5

    headline = request.POST.get('headline', '').strip()
    comment = request.POST.get('comment', '').strip()
    fit_rating = request.POST.get('fit_rating', 'true_to_size')
    if fit_rating not in ['runs_small', 'true_to_size', 'runs_large']:
        fit_rating = 'true_to_size'

    if not comment:
        messages.error(request, _('Please enter your review comments.'))
        return redirect(product.get_absolute_url())

    # Check verified purchase
    is_verified = False
    if request.user.is_authenticated:
        is_verified = OrderItem.objects.filter(
            order__user=request.user,
            order__status__in=['paid', 'processing', 'shipped', 'delivered'],
            product=product
        ).exists()

    ProductReview.objects.create(
        product=product,
        user=request.user if request.user.is_authenticated else None,
        customer_name=customer_name,
        rating=rating,
        headline=headline,
        comment=comment,
        fit_rating=fit_rating,
        is_verified_purchase=is_verified,
        is_approved=True,
    )

    messages.success(request, _('Thank you! Your review has been published.'))
    return redirect(f"{product.get_absolute_url()}#reviews")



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
            
    if request.GET.get('featured') == 'true':
        base_products = base_products.filter(is_featured=True)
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
        'is_sale': request.GET.get('sale') in ['true', '1'],
    }
    context.update(get_filter_context(request, base_queryset=base_products))
    return render(request, 'catalog/search.html', context)


from django.core.exceptions import PermissionDenied
def ratelimited_error(request, exception=None):
    from django.shortcuts import render
    return render(request, '429.html', status=429)

