from django.contrib import admin
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _
from .models import Banner, Coupon


@admin.register(Banner)
class BannerAdmin(admin.ModelAdmin):
    list_display = ('title', 'banner_preview', 'is_active', 'display_order', 'start_date', 'end_date')
    list_filter = ('is_active',)
    list_editable = ('is_active', 'display_order')
    fields = ('title', 'image', 'image_mobile', 'banner_preview', 'link_url', 'is_active', 'display_order', 'start_date', 'end_date')
    readonly_fields = ('banner_preview',)

    def banner_preview(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" style="max-width:300px; max-height:100px; '
                'border-radius:8px; border:1px solid #ddd;" />',
                obj.image.url
            )
        return '—'
    banner_preview.short_description = _('Preview')


@admin.register(Coupon)
class CouponAdmin(admin.ModelAdmin):
    list_display = (
        'code', 'discount_display', 'min_order_value',
        'usage_display', 'valid_from', 'valid_to', 'is_active',
    )
    list_filter = ('is_active', 'discount_type')
    search_fields = ('code',)
    list_editable = ('is_active',)

    def discount_display(self, obj):
        if obj.discount_type == Coupon.DiscountType.PERCENTAGE:
            return f'{obj.discount_value}%'
        return f'₹{obj.discount_value}'
    discount_display.short_description = _('Discount')

    def usage_display(self, obj):
        if obj.usage_limit:
            return f'{obj.times_used} / {obj.usage_limit}'
        return f'{obj.times_used} / ∞'
    usage_display.short_description = _('Usage')
