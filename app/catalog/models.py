"""
Catalog models — the heart of the store.

Category supports nested hierarchy (e.g. Mens > Ethnic Wear > Kurtas).
Product has scheduled sale pricing (WooCommerce-style).
ProductVariant holds size/color/stock combinations.
"""
from decimal import Decimal
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify
from django.utils.translation import gettext_lazy as _
from mptt.models import MPTTModel, TreeForeignKey



class Category(MPTTModel):
    """
    Hierarchical product category.
    Root categories: Kids, Mens, Womens.
    Sub-categories: e.g. Mens > Shirts, Kids > Boys > T-Shirts.
    """

    name = models.CharField(_('name'), max_length=200)
    slug = models.SlugField(_('slug'), max_length=220, unique=True)
    parent = TreeForeignKey(
        'self', on_delete=models.CASCADE,
        null=True, blank=True,
        related_name='children',
        verbose_name=_('parent category'),
        help_text=_('Leave empty for root categories (Kids, Mens, Womens).')
    )
    image = models.ImageField(
        _('category image'), upload_to='categories/', blank=True,
        help_text=_('Optional thumbnail shown on the homepage and category listing.')
    )
    description = models.TextField(_('description'), blank=True)
    is_active = models.BooleanField(_('active'), default=True)
    display_order = models.PositiveIntegerField(_('display order'), default=0)

    class Meta:
        verbose_name = _('category')
        verbose_name_plural = _('categories')

    class MPTTMeta:
        order_insertion_by = ['name']

    def __str__(self):
        if self.parent:
            return f'{self.parent} > {self.name}'
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse('catalog:category', kwargs={'slug': self.slug})

    @property
    def ancestors(self):
        """Return list of ancestor categories for breadcrumbs (MPTT optimized)."""
        return self.get_ancestors()

    def get_all_products(self):
        """Return products from this category and all descendants (MPTT optimized)."""
        descendants = self.get_descendants(include_self=True).filter(is_active=True)
        return Product.objects.filter(
            category__in=descendants, is_active=True
        )


class Brand(models.Model):
    """Product brand (e.g. Nike, FabIndia)."""
    name = models.CharField(_('name'), max_length=200, unique=True)
    slug = models.SlugField(_('slug'), max_length=220, unique=True)

    class Meta:
        verbose_name = _('brand')
        verbose_name_plural = _('brands')
        ordering = ['name']

    def __str__(self):
        return self.name


class ProductDetailCategory(models.Model):
    """
    Category/Group for product details/specifications.
    e.g. 'General Details', 'Fabric & Care', 'Style & Fit', 'Manufacturing & Origin'.
    Admins can create new categories via the Admin dashboard or directly from the Product form.
    """
    name = models.CharField(_('category name'), max_length=150, unique=True)
    display_order = models.PositiveIntegerField(_('display order'), default=0)

    class Meta:
        verbose_name = _('product detail category')
        verbose_name_plural = _('product detail categories')
        ordering = ['display_order', 'name']

    def __str__(self):
        return self.name

class Product(models.Model):
    """
    A product listing (e.g. "Men's Cotton Kurta").
    Variants (size/color combos) live in ProductVariant.
    Sale pricing is scheduled: sale_price displays only between sale_start and sale_end.
    """

    name = models.CharField(_('name'), max_length=300)
    slug = models.SlugField(_('slug'), max_length=320, unique=True)
    description = models.TextField(
        _('description'), blank=True,
        help_text=_('Detailed product description. Supports plain text.')
    )
    brand = models.ForeignKey(
        Brand, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='products', verbose_name=_('brand')
    )
    category = models.ForeignKey(
        Category, on_delete=models.CASCADE,
        related_name='products', verbose_name=_('category')
    )
    base_price = models.DecimalField(
        _('base price (₹)'), max_digits=10, decimal_places=2,
        help_text=_('Regular selling price in INR.')
    )

    # Scheduled sale pricing (WooCommerce-style)
    sale_price = models.DecimalField(
        _('sale price (₹)'), max_digits=10, decimal_places=2,
        null=True, blank=True,
        help_text=_('Discounted price. Leave blank if not on sale.')
    )
    sale_start = models.DateTimeField(
        _('sale starts'), null=True, blank=True,
        help_text=_('Sale begins at this date/time. Leave blank for immediate start.')
    )
    sale_end = models.DateTimeField(
        _('sale ends'), null=True, blank=True,
        help_text=_('Sale ends at this date/time. Leave blank for no end date.')
    )

    is_active = models.BooleanField(_('active'), default=True)
    is_featured = models.BooleanField(
        _('featured'), default=False,
        help_text=_('Show on homepage featured section.')
    )
    is_new_arrival = models.BooleanField(
        _('new arrival'), default=True,
        help_text=_('Show in new arrivals section.')
    )
    is_returnable = models.BooleanField(
        _('returnable'), default=True,
        help_text=_('Allow 7-day returns for this product. Uncheck for final-sale / custom items.')
    )
    is_exchangeable = models.BooleanField(
        _('exchangeable'), default=True,
        help_text=_('Allow size/color exchange for this product. Uncheck for custom-stitched items.')
    )

    created_at = models.DateTimeField(_('created'), auto_now_add=True)
    updated_at = models.DateTimeField(_('updated'), auto_now=True)

    class Meta:
        verbose_name = _('product')
        verbose_name_plural = _('products')
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['is_active', 'is_featured']),
            models.Index(fields=['is_active', 'is_new_arrival']),
            models.Index(fields=['category', 'is_active']),
            models.Index(fields=['-created_at']),
        ]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse('catalog:product_detail', kwargs={'slug': self.slug})

    @property
    def is_on_sale(self):
        """Check if the product is currently on sale."""
        if not self.sale_price:
            return False
        now = timezone.now()
        if self.sale_start and now < self.sale_start:
            return False
        if self.sale_end and now > self.sale_end:
            return False
        return True

    @property
    def effective_price(self):
        """Return sale price if on sale, otherwise base price."""
        if self.is_on_sale:
            return self.sale_price
        return self.base_price

    @property
    def discount_percent(self):
        """Calculate discount percentage for display badges."""
        if self.is_on_sale and self.base_price > 0:
            discount = ((self.base_price - self.sale_price) / self.base_price) * 100
            return int(round(discount))
        return 0

    @property
    def primary_image(self):
        """Return the primary product image or first available."""
        all_images = list(self.images.all())
        if not all_images:
            return None
        for img in all_images:
            if img.is_primary:
                return img
        return all_images[0]

    @property
    def in_stock(self):
        """True if any variant has stock > 0."""
        return any(v.stock > 0 for v in self.variants.all())

    @property
    def available_sizes(self):
        """Return distinct sizes with stock."""
        return sorted({v.size for v in self.variants.all() if v.stock > 0 and v.size})

    @property
    def available_colors(self):
        """Return distinct colors with stock."""
        colors = {}
        for v in self.variants.all():
            if v.stock > 0 and v.color:
                if v.color not in colors:
                    colors[v.color] = v.color_code
        return [{'color': c, 'color_code': cc} for c, cc in colors.items()]

    @property
    def has_specifications(self):
        """True if structured specifications exist or can be parsed from description."""
        return self.specifications.exists() or bool(self.parsed_specifications)

    @property
    def get_specifications(self):
        """
        Return structured specifications if they exist;
        otherwise fallback to parsed key-value pairs from description.
        """
        db_specs = list(self.specifications.select_related('category').all())
        if db_specs:
            return db_specs
        return self.parsed_specifications

    @property
    def grouped_specifications(self):
        """
        Return specifications grouped by detail category.
        Format: [{'category': category_obj_or_None, 'name': 'Category Name', 'specs': [...]}, ...]
        """
        specs = self.get_specifications
        if not specs:
            return []
        groups = {}
        for s in specs:
            cat = getattr(s, 'category', None) if not isinstance(s, dict) else s.get('category')
            cat_name = cat.name if cat else ''
            cat_order = cat.display_order if cat else 999
            if cat_name not in groups:
                groups[cat_name] = {
                    'category': cat,
                    'name': cat_name,
                    'order': cat_order,
                    'specs': []
                }
            groups[cat_name]['specs'].append(s)
        return sorted(groups.values(), key=lambda g: (g['order'], g['name']))

    @property
    def parsed_specifications(self):
        """
        Fallback parser that extracts 'Label: Value' lines from description
        if no ProductSpecification records exist in DB.
        """
        if self.specifications.exists() or not self.description:
            return []
        import re
        specs = []
        for line in self.description.splitlines():
            line = line.strip()
            if not line:
                continue
            if line.lower() in ['product details', 'top highlights', 'about this item', 'additional information']:
                continue
            match = re.match(r'^([^:\n\r]{2,40}):\s*(.+)$', line)
            if match:
                k, v = match.group(1).strip(), match.group(2).strip()
                if len(k) < 35 and len(v) < 150 and not k.lower().startswith('http'):
                    specs.append({'name': k, 'value': v, 'category': None})
        return specs

    @property
    def clean_description(self):
        """
        Returns description with raw key-value lines removed if specs exist.
        """
        if not self.description:
            return ""
        import re
        has_specs = self.specifications.exists() or bool(self.parsed_specifications)
        lines = []
        for line in self.description.splitlines():
            stripped = line.strip()
            if not stripped:
                lines.append("")
                continue
            if stripped.lower() in ['product details', 'top highlights', 'about this item', 'additional information']:
                continue
            is_spec = bool(re.match(r'^([^:\n\r]{2,40}):\s*(.+)$', stripped))
            if is_spec and has_specs:
                continue
            lines.append(line)
        cleaned = "\n".join(lines).strip()
        cleaned = re.sub(r'\n{3,}', '\n\n', cleaned)
        return cleaned or self.description

    @property
    def approved_reviews(self):
        """Return queryset of approved customer reviews."""
        return self.reviews.filter(is_approved=True)

    @property
    def review_count(self):
        """Total number of approved reviews."""
        return self.approved_reviews.count()

    @property
    def average_rating(self):
        """Average star rating (e.g. 4.8), or None if no reviews."""
        from django.db.models import Avg
        avg = self.approved_reviews.aggregate(avg=Avg('rating'))['avg']
        return round(float(avg), 1) if avg is not None else 0

    @property
    def rating_percentage(self):
        """Returns integer percentage for 5-star rating (0-100)."""
        if self.average_rating:
            return int(round((self.average_rating / 5.0) * 100))
        return 0

    @property
    def rating_breakdown(self):
        """Returns star count and percentage breakdown for 5, 4, 3, 2, 1 stars."""
        total = self.review_count
        if total == 0:
            return []
        breakdown = []
        for star in [5, 4, 3, 2, 1]:
            count = self.approved_reviews.filter(rating=star).count()
            pct = int(round((count / total) * 100))
            breakdown.append({'star': star, 'count': count, 'percent': pct})
        return breakdown

    @property
    def fit_breakdown(self):
        """Returns summary percentages of fit ratings."""
        total = self.review_count
        if total == 0:
            return {'true_to_size': 100, 'runs_small': 0, 'runs_large': 0}
        true_cnt = self.approved_reviews.filter(fit_rating='true_to_size').count()
        small_cnt = self.approved_reviews.filter(fit_rating='runs_small').count()
        large_cnt = self.approved_reviews.filter(fit_rating='runs_large').count()
        return {
            'true_to_size': int(round((true_cnt / total) * 100)),
            'runs_small': int(round((small_cnt / total) * 100)),
            'runs_large': int(round((large_cnt / total) * 100)),
        }



class ProductVariant(models.Model):
    """
    A specific size/color combination of a product.
    Each variant tracks its own stock count and optional price override.
    """

    SIZE_CHOICES = [
        ('XS', 'XS'),
        ('S', 'S'),
        ('M', 'M'),
        ('L', 'L'),
        ('XL', 'XL'),
        ('XXL', 'XXL'),
        ('3XL', '3XL'),
        # Kids sizes
        ('0-6M', '0-6 Months'),
        ('6-12M', '6-12 Months'),
        ('1-2Y', '1-2 Years'),
        ('2-3Y', '2-3 Years'),
        ('3-4Y', '3-4 Years'),
        ('4-5Y', '4-5 Years'),
        ('5-6Y', '5-6 Years'),
        ('6-7Y', '6-7 Years'),
        ('7-8Y', '7-8 Years'),
        ('8-10Y', '8-10 Years'),
        ('10-12Y', '10-12 Years'),
        ('12-14Y', '12-14 Years'),
        ('FREE', 'Free Size'),
    ]

    product = models.ForeignKey(
        Product, on_delete=models.CASCADE,
        related_name='variants', verbose_name=_('product')
    )
    size = models.CharField(
        _('size'), max_length=10, choices=SIZE_CHOICES,
        help_text=_('Select the size for this variant.')
    )
    color = models.CharField(
        _('color name'), max_length=50,
        help_text=_('e.g. Red, Navy Blue, Maroon')
    )
    color_code = models.CharField(
        _('color hex code'), max_length=7, blank=True,
        help_text=_('Hex code for the color swatch, e.g. #FF0000')
    )
    stock = models.PositiveIntegerField(
        _('stock quantity'), default=0,
        help_text=_('Number of items available.')
    )
    price_override = models.DecimalField(
        _('price override (₹)'), max_digits=10, decimal_places=2,
        null=True, blank=True,
        help_text=_('If set, this price is used instead of the product base price.')
    )
    sku = models.CharField(
        _('Product ID'), max_length=100,
        help_text=_('Product ID code. Same for different colors, different for different sizes.')
    )

    # Package dimensions for accurate shipping cost calculation
    weight_kg = models.DecimalField(
        _('weight (kg)'), max_digits=5, decimal_places=3,
        default=Decimal('0.500'),
        help_text=_('Shipping weight in kilograms (e.g. 0.350 for 350g).')
    )
    length_cm = models.PositiveSmallIntegerField(
        _('length (cm)'), default=25,
        help_text=_('Package length in cm.')
    )
    breadth_cm = models.PositiveSmallIntegerField(
        _('breadth (cm)'), default=20,
        help_text=_('Package breadth in cm.')
    )
    height_cm = models.PositiveSmallIntegerField(
        _('height (cm)'), default=10,
        help_text=_('Package height in cm.')
    )

    class Meta:
        verbose_name = _('product variant')
        verbose_name_plural = _('product variants')
        ordering = ['size', 'color']
        unique_together = [('product', 'size', 'color')]
        indexes = [
            models.Index(fields=['product', 'size', 'color']),
            models.Index(fields=['stock']),
        ]

    def __str__(self):
        return f'{self.product.name} — {self.size} / {self.color}'

    @property
    def effective_price(self):
        """Variant-level price: override > product effective price."""
        if self.price_override is not None:
            return self.price_override
        return self.product.effective_price

    @property
    def in_stock(self):
        return self.stock > 0

    def clean(self):
        super().clean()
        if self.sku and self.size:
            sku_clean = self.sku.strip()
            # Rule: Product ID (SKU) CANNOT be the same for different sizes,
            # but CAN be the same for different colors of the same size.
            if getattr(self, 'product_id', None):
                conflicts = ProductVariant.objects.filter(
                    product_id=self.product_id,
                    sku__iexact=sku_clean
                ).exclude(size=self.size)
                if self.pk:
                    conflicts = conflicts.exclude(pk=self.pk)
                conflict = conflicts.first()
                if conflict:
                    raise ValidationError({
                        'sku': _(
                            f"Product ID '{sku_clean}' is already assigned to size '{conflict.size}' for this product. "
                            f"Different sizes cannot share the same Product ID, but multiple colors of size '{conflict.size}' can."
                        )
                    })

    def save(self, *args, **kwargs):
        if self.sku:
            self.sku = self.sku.strip()
        super().save(*args, **kwargs)


class ProductImage(models.Model):
    """Product gallery image. Tag with a color to enable color-based image switching."""

    product = models.ForeignKey(
        Product, on_delete=models.CASCADE,
        related_name='images', verbose_name=_('product')
    )
    image = models.ImageField(
        _('image'), upload_to='products/images/',
        help_text=_('Recommended: 800×1000 px, JPG or WebP.')
    )
    color = models.CharField(
        _('color'), max_length=50, blank=True,
        help_text=_('Tag this image to a specific color variant (e.g. "Red"). Leave blank to show for all colors.')
    )
    alt_text = models.CharField(
        _('alt text'), max_length=200, blank=True,
        help_text=_('Describe the image for accessibility and SEO.')
    )
    is_primary = models.BooleanField(
        _('primary image'), default=False,
        help_text=_('The main image shown on listings and thumbnails.')
    )
    display_order = models.PositiveIntegerField(_('display order'), default=0)

    class Meta:
        verbose_name = _('product image')
        verbose_name_plural = _('product images')
        ordering = ['display_order']

    def __str__(self):
        label = '(Primary) ' if self.is_primary else ''
        return f'{label}{self.product.name} — Image {self.display_order}'


class ProductVideo(models.Model):
    """Product video (how-to-style, fabric detail, etc.)."""

    product = models.ForeignKey(
        Product, on_delete=models.CASCADE,
        related_name='videos', verbose_name=_('product')
    )
    video = models.FileField(
        _('video'), upload_to='products/videos/',
        help_text=_('MP4 format, H.264 codec, keep under 50 MB.')
    )
    title = models.CharField(_('title'), max_length=200, blank=True)
    display_order = models.PositiveIntegerField(_('display order'), default=0)

    class Meta:
        verbose_name = _('product video')
        verbose_name_plural = _('product videos')
        ordering = ['display_order']

    def __str__(self):
        return f'{self.product.name} — Video {self.display_order}'


class ProductSpecification(models.Model):
    """
    Structured key-value product detail / specification.
    e.g. Color: Pink/White, Material: Khadi, Fit: Regular Fit, Occasion: Festive.
    Supports grouping into ProductDetailCategory (e.g. Fabric & Care, Style & Fit).
    """
    product = models.ForeignKey(
        Product, on_delete=models.CASCADE,
        related_name='specifications', verbose_name=_('product')
    )
    category = models.ForeignKey(
        ProductDetailCategory, on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='specifications', verbose_name=_('detail category'),
        help_text=_('Optional category/group (e.g. Fabric & Care). Click "+" to add a new category.')
    )
    name = models.CharField(
        _('attribute name'), max_length=150,
        help_text=_('e.g. Color, Material, Pattern, Fit, Occasion, Neck Type, Sleeve Length')
    )
    value = models.CharField(
        _('attribute value'), max_length=300,
        help_text=_('e.g. Pink/White, Khadi, Embroidered, Regular Fit, Festive')
    )
    display_order = models.PositiveIntegerField(_('display order'), default=0)

    class Meta:
        verbose_name = _('product specification')
        verbose_name_plural = _('product specifications')
        ordering = ['category__display_order', 'display_order', 'id']

    def __str__(self):
        return f"{self.name}: {self.value}"


class ProductReview(models.Model):
    """
    Customer review and star rating for a product.
    Includes fit feedback, verified buyer flag, and moderation approval.
    """
    class FitRating(models.TextChoices):
        RUNS_SMALL = 'runs_small', _('Runs Small')
        TRUE_TO_SIZE = 'true_to_size', _('True to Size')
        RUNS_LARGE = 'runs_large', _('Runs Large')

    product = models.ForeignKey(
        Product, on_delete=models.CASCADE,
        related_name='reviews', verbose_name=_('product')
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='product_reviews', verbose_name=_('customer')
    )
    customer_name = models.CharField(_('customer name'), max_length=120)
    rating = models.PositiveSmallIntegerField(
        _('rating (1-5)'),
        choices=[(i, f"{i} Stars") for i in range(1, 6)],
        default=5
    )
    headline = models.CharField(_('headline'), max_length=200, blank=True)
    comment = models.TextField(_('review comment'))
    fit_rating = models.CharField(
        _('fit feedback'), max_length=20,
        choices=FitRating.choices, default=FitRating.TRUE_TO_SIZE
    )
    is_verified_purchase = models.BooleanField(
        _('verified purchase'), default=False,
        help_text=_('True if customer bought this item in an order.')
    )
    is_approved = models.BooleanField(
        _('approved'), default=True,
        help_text=_('Uncheck to hide review from public view.')
    )
    created_at = models.DateTimeField(_('submitted at'), auto_now_add=True)

    class Meta:
        verbose_name = _('product review')
        verbose_name_plural = _('product reviews')
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['product', 'is_approved', '-created_at']),
        ]

    def __str__(self):
        return f"{self.customer_name} - {self.rating}★ on {self.product.name}"


# -----------------------------------------------------------------------------
# Signals for Auto-Deleting Media from Cloudinary

# -----------------------------------------------------------------------------
from django.db.models.signals import post_delete
from django.dispatch import receiver

@receiver(post_delete, sender=ProductImage)
def auto_delete_product_image_on_delete(sender, instance, **kwargs):
    """Deletes image from Cloudinary when the ProductImage is deleted."""
    if instance.image:
        instance.image.delete(save=False)

@receiver(post_delete, sender=ProductVideo)
def auto_delete_product_video_on_delete(sender, instance, **kwargs):
    """Deletes video from Cloudinary when the ProductVideo is deleted."""
    if instance.video:
        instance.video.delete(save=False)

@receiver(post_delete, sender=Category)
def auto_delete_category_image_on_delete(sender, instance, **kwargs):
    """Deletes image from Cloudinary when the Category is deleted."""
    if instance.image:
        instance.image.delete(save=False)

# -----------------------------------------------------------------------------
# Signals for Auto-Clearing Redis Cache
# -----------------------------------------------------------------------------
from django.core.cache import cache
from django.db.models.signals import post_save

def clear_catalog_cache(sender, **kwargs):
    """
    Instantly wipes the homepage Redis cache whenever a Product or Category 
    is added, updated, or deleted. This prevents "ghost" products from showing up.
    """
    cache.delete_many([
        'home_featured',
        'home_new_arrivals',
        'home_banners',
        'home_instagram_posts'
    ])

# Connect the cache clearer to both save and delete actions for Products & Categories
post_save.connect(clear_catalog_cache, sender=Product)
post_delete.connect(clear_catalog_cache, sender=Product)
post_save.connect(clear_catalog_cache, sender=Category)
post_delete.connect(clear_catalog_cache, sender=Category)
