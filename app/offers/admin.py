from django.contrib import admin
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _
from .models import Banner, Coupon, SaleLabel, InstagramPost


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


@admin.register(SaleLabel)
class SaleLabelAdmin(admin.ModelAdmin):
    list_display = (
        'text_preview', 'label_preview', 'is_active',
        'display_order', 'start_date', 'end_date',
    )
    list_filter = ('is_active',)
    list_editable = ('is_active', 'display_order')
    search_fields = ('text',)
    fields = (
        'text', 'link_url', 'icon', 'bg_color', 'text_color',
        'label_preview', 'is_active', 'display_order', 'start_date', 'end_date',
    )
    readonly_fields = ('label_preview',)

    def text_preview(self, obj):
        return obj.text[:80] + ('…' if len(obj.text) > 80 else '')
    text_preview.short_description = _('Label Text')

    def label_preview(self, obj):
        bg = obj.bg_color or 'linear-gradient(135deg, #BC187F, #E91E9D)'
        color = obj.text_color or '#FFFFFF'
        icon_html = f'<i class="bi {obj.icon}" style="margin-right:6px;"></i>' if obj.icon else ''
        bg_style = f'background: {bg};' if not bg.startswith('linear') else f'background: {bg};'
        return format_html(
            '<span style="display:inline-block; padding:6px 16px; border-radius:20px; '
            'font-size:13px; font-weight:600; color:{color}; {bg_style}">'
            '{icon}{text}</span>',
            color=color, bg_style=bg_style, icon=format_html(icon_html), text=obj.text[:60],
        )
    label_preview.short_description = _('Preview')


@admin.register(InstagramPost)
class InstagramPostAdmin(admin.ModelAdmin):
    list_display = ('image_thumb', 'title', 'likes_count', 'comments_count', 'display_order', 'is_active', 'created_at')
    list_filter = ('is_active',)
    list_editable = ('display_order', 'is_active')
    search_fields = ('title', 'post_url')
    fields = ('title', 'image', 'image_preview', 'post_url', 'likes_count', 'comments_count', 'display_order', 'is_active')
    readonly_fields = ('image_preview',)

    def image_thumb(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" style="width:50px; height:50px; object-fit:cover; border-radius:8px; border:1px solid #eee;" />',
                obj.image.url
            )
        return '—'
    image_thumb.short_description = _('Photo')

    def image_preview(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" style="max-width:300px; max-height:300px; border-radius:12px; border:1px solid #ddd;" />',
                obj.image.url
            )
        return '—'
    image_preview.short_description = _('Preview')


