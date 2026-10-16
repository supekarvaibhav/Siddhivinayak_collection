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


from .models import FlashSale

@admin.register(FlashSale)
class FlashSaleAdmin(admin.ModelAdmin):
    list_display = (
        'title', 'status_badge', 'theme', 'coupon_code',
        'start_time', 'end_time', 'time_remaining_display',
        'is_active', 'priority',
    )
    list_filter = ('is_active', 'theme')
    list_editable = ('is_active', 'priority')
    search_fields = ('title', 'headline', 'coupon_code')
    readonly_fields = ('status_badge', 'time_remaining_display', 'live_preview')
    fieldsets = (
        (_('Campaign Details'), {
            'fields': ('title', 'badge_text', 'headline', 'subheadline', 'coupon_code', 'cta_text', 'cta_link')
        }),
        (_('Schedule & Status'), {
            'fields': ('start_time', 'end_time', 'is_active', 'priority', 'status_badge', 'time_remaining_display')
        }),
        (_('Visual Styling & Theme'), {
            'fields': ('theme', 'live_preview')
        }),
        (_('Placement & Visibility'), {
            'fields': ('show_on_homepage', 'show_on_pdp')
        }),
    )

    def status_badge(self, obj):
        if not obj.pk:
            return '—'
        if not obj.is_active:
            return format_html('<span style="background:#e5e7eb; color:#4b5563; font-weight:700; padding:4px 10px; border-radius:12px; font-size:11px;">⏸ Disabled</span>')
        if obj.is_live:
            return format_html('<span style="background:#dcfce7; color:#15803d; font-weight:700; padding:4px 10px; border-radius:12px; font-size:11px;">🟢 LIVE NOW</span>')
        if obj.is_upcoming:
            return format_html('<span style="background:#fef9c3; color:#a16207; font-weight:700; padding:4px 10px; border-radius:12px; font-size:11px;">🟡 Upcoming</span>')
        return format_html('<span style="background:#fee2e2; color:#b91c1c; font-weight:700; padding:4px 10px; border-radius:12px; font-size:11px;">⚪ Expired</span>')
    status_badge.short_description = _('Status')

    def time_remaining_display(self, obj):
        if not obj.pk:
            return '—'
        if not obj.is_live:
            return '—'
        secs = obj.seconds_remaining
        days = secs // 86400
        hours = (secs % 86400) // 3600
        mins = (secs % 3600) // 60
        if days > 0:
            return f"{days}d {hours}h {mins}m left"
        return f"{hours}h {mins}m left"
    time_remaining_display.short_description = _('Time Left')

    def live_preview(self, obj):
        if not obj.pk:
            return 'Save to view live preview'
        css = obj.theme_css
        return format_html(
            '<div style="background:{}; padding:14px 20px; border-radius:14px; color:#fff; display:flex; align-items:center; gap:16px; flex-wrap:wrap; box-shadow:0 6px 20px rgba(0,0,0,0.15);">'
            '  <span style="background:{}; color:{}; font-size:11px; font-weight:800; padding:4px 10px; border-radius:20px; letter-spacing:0.5px;">{}</span>'
            '  <span style="font-weight:700; font-size:14px;">{}</span>'
            '  <span style="background:{}; border:1px solid {}; padding:4px 12px; border-radius:8px; font-family:monospace; font-weight:700; font-size:12px;">CODE: {}</span>'
            '  <span style="margin-left:auto; background:{}; color:{}; padding:6px 16px; border-radius:20px; font-weight:700; font-size:12px;">{}</span>'
            '</div>',
            css['bg_gradient'],
            css['badge_bg'], css['badge_text'], obj.badge_text,
            obj.headline,
            css['pill_bg'], css['border_color'], obj.coupon_code or 'N/A',
            css['btn_bg'], css['btn_text'], obj.cta_text
        )
    live_preview.short_description = _('Theme Preview')



