from django import forms
from django.contrib import admin
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _
from import_export.admin import ImportExportModelAdmin
from modeltranslation.admin import TranslationAdmin
from .models import (
    Category, Product, ProductVariant, ProductImage, ProductVideo, Brand,
    ProductDetailCategory, ProductSpecification, ProductReview
)

from .resources import ProductResource, ProductVariantResource

# ── Custom Forms ──────────────────────────────

class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True

class ProductAdminForm(forms.ModelForm):
    bulk_color = forms.CharField(
        label=_("Tag Color for Bulk Upload"),
        required=False,
        widget=forms.TextInput(attrs={
            'list': 'product-variant-colors-list',
            'placeholder': _("Choose from variants below or type custom color..."),
            'class': 'form-control bulk-color-input',
        }),
        help_text=_("Choose or type a color to tag all images uploaded below. Leave blank for no color.")
    )
    bulk_images = forms.FileField(
        label=_("Bulk Upload Images"),
        required=False,
        widget=MultipleFileInput(attrs={'multiple': True}),
        help_text=_("Select multiple images at once from your computer. They will automatically be added to this product.")
    )

    class Meta:
        model = Product
        fields = '__all__'


@admin.register(Brand)
class BrandAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug')
    prepopulated_fields = {'slug': ('name',)}
    search_fields = ('name',)



# ── Inlines ──────────────────────────────────

class ProductVariantInlineFormSet(forms.BaseInlineFormSet):
    """
    Validates that:
    1. Product ID (SKU) CANNOT be the same for different sizes on the same product.
    2. Product ID (SKU) CAN be the same for different colors of the same size.
    """
    def clean(self):
        super().clean()
        if any(self.errors):
            return

        sku_to_size = {}
        for form in self.forms:
            if not form.is_valid() or form.cleaned_data.get('DELETE', False):
                continue

            sku = form.cleaned_data.get('sku')
            size = form.cleaned_data.get('size')
            if not sku or not size:
                continue

            sku_clean = sku.strip().upper()
            if sku_clean in sku_to_size:
                existing_size = sku_to_size[sku_clean]
                if existing_size != size:
                    msg = _(
                        f"Product ID '{sku.strip()}' cannot be used for different sizes ('{existing_size}' and '{size}'). "
                        f"Each size must have a unique Product ID, though multiple colors of size '{existing_size}' may share it."
                    )
                    form.add_error('sku', msg)
                    form.add_error('size', msg)
            else:
                sku_to_size[sku_clean] = size


class ProductVariantInline(admin.TabularInline):
    model = ProductVariant
    formset = ProductVariantInlineFormSet
    extra = 1
    fields = ('sku', 'size', 'color', 'color_code', 'stock', 'price_override',
              'weight_kg', 'length_cm', 'breadth_cm', 'height_cm')
    show_change_link = True

    def get_extra(self, request, obj=None, **kwargs):
        return 1 if obj else 3


class ProductImageForm(forms.ModelForm):
    class Meta:
        model = ProductImage
        fields = '__all__'
        widgets = {
            'color': forms.TextInput(attrs={
                'placeholder': _('Type custom color (or pick from dropdown)...'),
                'class': 'form-control product-image-color-input',
            }),
        }


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    form = ProductImageForm
    extra = 1
    fields = ('image', 'image_preview', 'color', 'alt_text', 'is_primary', 'display_order')
    readonly_fields = ('image_preview',)

    def image_preview(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" style="height:60px; border-radius:6px;" />',
                obj.image.url
            )
        return '—'
    image_preview.short_description = _('Preview')


class ProductVideoInline(admin.TabularInline):
    model = ProductVideo
    extra = 0
    fields = ('video', 'title', 'display_order')


class ProductSpecificationForm(forms.ModelForm):
    class Meta:
        model = ProductSpecification
        fields = '__all__'
        widgets = {
            'name': forms.TextInput(attrs={
                'placeholder': _('Type custom attribute (or pick from dropdown)...'),
                'class': 'form-control spec-name-input',
            }),
            'value': forms.TextInput(attrs={
                'placeholder': _('Type custom value (or pick from dropdown)...'),
                'class': 'form-control spec-value-input',
            }),
        }


class ProductSpecificationInline(admin.TabularInline):
    """Inline for adding structured product details / specifications."""
    model = ProductSpecification
    form = ProductSpecificationForm
    extra = 3
    fields = ('category', 'name', 'value', 'display_order')
    verbose_name = _('Product Detail')
    verbose_name_plural = _('Product Details')


# ── Product Detail Category Admin ─────────────

@admin.register(ProductDetailCategory)
class ProductDetailCategoryAdmin(admin.ModelAdmin):
    """
    Allows admin to view, create and organize detail categories
    (e.g., General Details, Fabric & Care, Style & Fit, Dimensions).
    """
    list_display = ('name', 'display_order', 'specifications_count')
    list_editable = ('display_order',)
    search_fields = ('name',)
    ordering = ('display_order', 'name')

    def specifications_count(self, obj):
        return obj.specifications.count()
    specifications_count.short_description = _('Specifications Using This')


# ── Category Admin ───────────────────────────

@admin.register(Category)
class CategoryAdmin(TranslationAdmin):
    list_display = ('name', 'parent', 'is_active', 'display_order', 'product_count')
    list_filter = ('is_active', 'parent')
    list_editable = ('display_order', 'is_active')
    search_fields = ('name',)
    prepopulated_fields = {'slug': ('name',)}

    def product_count(self, obj):
        return obj.products.count()
    product_count.short_description = _('Products')


# ── Product Admin ────────────────────────────

@admin.register(Product)
class ProductAdmin(TranslationAdmin, ImportExportModelAdmin):
    resource_class = ProductResource
    form = ProductAdminForm

    list_display = (
        'name', 'brand', 'category', 'base_price', 'sale_display',
        'is_active', 'is_featured', 'is_returnable', 'is_exchangeable', 'stock_status', 'created_at',
    )
    list_filter = ('brand', 'category', 'is_active', 'is_featured', 'is_new_arrival', 'is_returnable', 'is_exchangeable')
    list_editable = ('base_price', 'is_active', 'is_featured', 'is_returnable', 'is_exchangeable')
    search_fields = ('name', 'brand__name', 'variants__sku')
    prepopulated_fields = {'slug': ('name',)}
    date_hierarchy = 'created_at'

    fieldsets = (
        (None, {
            'fields': ('name', 'slug', 'brand', 'category', 'description'),
        }),
        (_('Pricing'), {
            'fields': ('base_price', 'sale_price', 'sale_start', 'sale_end'),
            'description': _('Set sale_price + date range for automatic scheduled discounts.'),
        }),
        (_('Bulk Image Upload'), {
            'fields': ('bulk_color', 'bulk_images'),
            'description': _('Quickly upload multiple images for a specific color variant. Hold CTRL/CMD to select multiple files.'),
        }),
        (_('Visibility'), {
            'fields': ('is_active', 'is_featured', 'is_new_arrival'),
        }),
        (_('Return & Exchange Policy'), {
            'fields': ('is_returnable', 'is_exchangeable'),
            'description': _('Control whether this product is eligible for returns and/or exchanges.'),
        }),
    )

    inlines = [ProductSpecificationInline, ProductVariantInline, ProductImageInline, ProductVideoInline]

    actions = [
        'activate_products', 'deactivate_products', 'mark_featured',
        'extract_specifications_from_description'
    ]

    @admin.action(description=_('Extract specifications from description into Product Details'))
    def extract_specifications_from_description(self, request, queryset):
        """
        Parses 'Key: Value' lines from description into structured ProductSpecification
        objects and cleans up the description paragraph.
        """
        import re
        total_extracted = 0
        default_cat, _ = ProductDetailCategory.objects.get_or_create(
            name='General Details', defaults={'display_order': 0}
        )
        for product in queryset:
            if not product.description:
                continue
            lines = product.description.splitlines()
            remaining_lines = []
            extracted_for_prod = 0
            
            for line in lines:
                stripped = line.strip()
                if not stripped:
                    remaining_lines.append('')
                    continue
                if stripped.lower() in ['product details', 'top highlights', 'about this item', 'additional information']:
                    continue
                m = re.match(r'^([^:\n\r]{2,40}):\s*(.+)$', stripped)
                if m and len(m.group(1).strip()) < 35 and len(m.group(2).strip()) < 150 and not m.group(1).lower().startswith('http'):
                    name = m.group(1).strip()
                    val = m.group(2).strip()
                    ProductSpecification.objects.get_or_create(
                        product=product,
                        name=name,
                        defaults={'value': val, 'category': default_cat, 'display_order': extracted_for_prod}
                    )
                    extracted_for_prod += 1
                else:
                    remaining_lines.append(line)
            
            if extracted_for_prod > 0:
                clean_desc = '\n'.join(remaining_lines).strip()
                clean_desc = re.sub(r'\n{3,}', '\n\n', clean_desc)
                product.description = clean_desc
                product.save(update_fields=['description'])
                total_extracted += extracted_for_prod
        
        self.message_user(request, f"Successfully extracted {total_extracted} specifications across selected products.")

    def changeform_view(self, request, object_id=None, form_url='', extra_context=None):
        extra_context = extra_context or {}
        try:
            db_spec_names = list(
                ProductSpecification.objects.values_list('name', flat=True).distinct()[:100]
            )
            db_spec_values = list(
                ProductSpecification.objects.values_list('value', flat=True).distinct()[:150]
            )
        except Exception:
            db_spec_names = []
            db_spec_values = []
        extra_context['db_spec_names'] = [n for n in db_spec_names if n]
        extra_context['db_spec_values'] = [v for v in db_spec_values if v]
        return super().changeform_view(request, object_id, form_url, extra_context=extra_context)

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        
        # Handle bulk images upload
        images = request.FILES.getlist('bulk_images')
        color = form.cleaned_data.get('bulk_color', '').strip()
        
        if images:
            # Find the highest existing display order
            last_order = obj.images.order_by('-display_order').first()
            start_order = last_order.display_order + 1 if last_order else 0
            
            for i, img in enumerate(images):
                ProductImage.objects.create(
                    product=obj,
                    image=img,
                    color=color,
                    display_order=start_order + i
                )

    def sale_display(self, obj):
        if obj.is_on_sale:
            return format_html(
                '<span style="color:#28a745; font-weight:bold;">₹{}</span> '
                '<span style="text-decoration:line-through; color:#999;">₹{}</span> '
                '<span style="background:#BC187F; color:#fff; padding:1px 6px; '
                'border-radius:4px; font-size:11px;">-{}%</span>',
                obj.sale_price, obj.base_price, obj.discount_percent
            )
        return f'₹{obj.base_price}'
    sale_display.short_description = _('Price')

    def stock_status(self, obj):
        total = sum(v.stock for v in obj.variants.all())
        if total == 0:
            return format_html('<span style="color:#dc3545;">Out of Stock</span>')
        elif total < 5:
            return format_html('<span style="color:#ffc107;">Low ({})</span>', total)
        return format_html('<span style="color:#28a745;">{} in stock</span>', total)
    stock_status.short_description = _('Stock')

    @admin.action(description=_('Activate selected products'))
    def activate_products(self, request, queryset):
        queryset.update(is_active=True)

    @admin.action(description=_('Deactivate selected products'))
    def deactivate_products(self, request, queryset):
        queryset.update(is_active=False)

    @admin.action(description=_('Mark as featured'))
    def mark_featured(self, request, queryset):
        queryset.update(is_featured=True)


# ── ProductVariant Admin ─────────────────────

class LowStockFilter(admin.SimpleListFilter):
    title = _('stock level')
    parameter_name = 'stock_level'

    def lookups(self, request, model_admin):
        return (
            ('out', _('Out of Stock (0)')),
            ('low', _('Low Stock (1–3)')),
            ('healthy', _('In Stock (>3)')),
        )

    def queryset(self, request, queryset):
        if self.value() == 'out':
            return queryset.filter(stock=0)
        if self.value() == 'low':
            return queryset.filter(stock__gt=0, stock__lte=3)
        if self.value() == 'healthy':
            return queryset.filter(stock__gt=3)
        return queryset


@admin.register(ProductVariant)
class ProductVariantAdmin(ImportExportModelAdmin):
    resource_class = ProductVariantResource

    list_display = ('get_product_id', 'product', 'size', 'color', 'stock_badge', 'stock', 'effective_price')
    list_filter = (LowStockFilter, 'size', 'product__category')
    search_fields = ('sku', 'product__name', 'color')
    list_editable = ('stock',)

    def get_product_id(self, obj):
        return obj.sku
    get_product_id.short_description = _('Product ID')
    get_product_id.admin_order_field = 'sku'

    def stock_badge(self, obj):
        if obj.stock == 0:
            return format_html('<span style="color:#fff; background:#EF4444; padding:2px 8px; border-radius:12px; font-weight:bold; font-size:11px;">Out of Stock</span>')
        elif obj.stock <= 3:
            return format_html('<span style="color:#78350F; background:#FDE68A; padding:2px 8px; border-radius:12px; font-weight:bold; font-size:11px;">Low ({})</span>', obj.stock)
        return format_html('<span style="color:#065F46; background:#D1FAE5; padding:2px 8px; border-radius:12px; font-weight:bold; font-size:11px;">{} in stock</span>', obj.stock)
    stock_badge.short_description = _('Stock Status')

    actions = ['mark_out_of_stock']

    @admin.action(description=_('Mark selected as out of stock'))
    def mark_out_of_stock(self, request, queryset):
        queryset.update(stock=0)


# ── ProductReview Admin ──────────────────────

@admin.register(ProductReview)
class ProductReviewAdmin(admin.ModelAdmin):
    list_display = ('product', 'customer_name', 'rating_stars', 'fit_rating_display', 'verified_badge', 'is_approved', 'created_at')
    list_filter = ('rating', 'fit_rating', 'is_verified_purchase', 'is_approved', 'created_at')
    search_fields = ('product__name', 'customer_name', 'headline', 'comment')
    list_editable = ('is_approved',)
    actions = ['approve_reviews', 'reject_reviews']

    def rating_stars(self, obj):
        stars = '★' * obj.rating + '☆' * (5 - obj.rating)
        color = '#F59E0B' if obj.rating >= 4 else '#DC2626'
        return format_html('<span style="color:{}; font-size:14px; font-weight:bold;">{}</span>', color, stars)
    rating_stars.short_description = _('Rating')
    rating_stars.admin_order_field = 'rating'

    def fit_rating_display(self, obj):
        return obj.get_fit_rating_display()
    fit_rating_display.short_description = _('Fit')

    def verified_badge(self, obj):
        if obj.is_verified_purchase:
            return format_html('<span style="color:#065F46; background:#D1FAE5; padding:2px 8px; border-radius:10px; font-size:11px; font-weight:bold;">✓ Verified</span>')
        return format_html('<span style="color:#6B7280; font-size:11px;">Standard</span>')
    verified_badge.short_description = _('Purchase Status')

    @admin.action(description=_('Approve selected reviews'))
    def approve_reviews(self, request, queryset):
        queryset.update(is_approved=True)

    @admin.action(description=_('Hide / Reject selected reviews'))
    def reject_reviews(self, request, queryset):
        queryset.update(is_approved=False)

