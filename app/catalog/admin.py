from django.contrib import admin
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _
from import_export.admin import ImportExportModelAdmin
from modeltranslation.admin import TranslationAdmin
from .models import Category, Product, ProductVariant, ProductImage, ProductVideo, Brand
from .resources import ProductResource, ProductVariantResource

@admin.register(Brand)
class BrandAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug')
    prepopulated_fields = {'slug': ('name',)}
    search_fields = ('name',)



# ── Inlines ──────────────────────────────────

class ProductVariantInline(admin.TabularInline):
    model = ProductVariant
    extra = 1
    fields = ('sku', 'size', 'color', 'color_code', 'stock', 'price_override')
    show_change_link = True

    def get_extra(self, request, obj=None, **kwargs):
        return 1 if obj else 3


class ProductImageInline(admin.TabularInline):
    model = ProductImage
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

    list_display = (
        'name', 'brand', 'category', 'base_price', 'sale_display',
        'is_active', 'is_featured', 'stock_status', 'created_at',
    )
    list_filter = ('brand', 'category', 'is_active', 'is_featured', 'is_new_arrival')
    list_editable = ('is_active', 'is_featured')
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
        (_('Visibility'), {
            'fields': ('is_active', 'is_featured', 'is_new_arrival'),
        }),
    )

    inlines = [ProductVariantInline, ProductImageInline, ProductVideoInline]

    actions = ['activate_products', 'deactivate_products', 'mark_featured']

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

@admin.register(ProductVariant)
class ProductVariantAdmin(ImportExportModelAdmin):
    resource_class = ProductVariantResource

    list_display = ('get_product_id', 'product', 'size', 'color', 'stock', 'effective_price')
    list_filter = ('size', 'product__category')
    search_fields = ('sku', 'product__name', 'color')
    list_editable = ('stock',)

    def get_product_id(self, obj):
        return obj.sku
    get_product_id.short_description = _('Product ID')
    get_product_id.admin_order_field = 'sku'

    actions = ['mark_out_of_stock']

    @admin.action(description=_('Mark selected as out of stock'))
    def mark_out_of_stock(self, request, queryset):
        queryset.update(stock=0)
