from django.contrib import admin
from django.utils.html import format_html
from django.contrib import messages
from django.utils.translation import gettext_lazy as _
from .models import Order, OrderItem


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ('product_name', 'variant_info', 'quantity', 'unit_price', 'total_price')
    fields = ('product_name', 'variant_info', 'quantity', 'unit_price', 'total_price')

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        'order_number', 'full_name', 'phone', 'city',
        'final_amount_display', 'status_badge', 'email_status_badge', 'created_at',
    )
    list_filter = ('status', 'confirmation_email_sent', 'created_at', 'state')
    search_fields = ('order_number', 'full_name', 'email', 'phone')
    date_hierarchy = 'created_at'
    readonly_fields = (
        'order_number', 'confirmation_email_sent', 'razorpay_order_id', 'razorpay_payment_id',
        'razorpay_signature', 'created_at', 'updated_at',
    )
    actions = ['resend_order_confirmation_email']

    fieldsets = (
        (_('Order Info'), {
            'fields': ('order_number', 'user', 'status', 'confirmation_email_sent', 'created_at', 'updated_at'),
        }),
        (_('Customer & Shipping'), {
            'fields': (
                'full_name', 'email', 'phone',
                'address_line_1', 'address_line_2',
                'city', 'state', 'pincode',
            ),
        }),
        (_('Financials'), {
            'fields': (
                'total_amount', 'discount_amount',
                'shipping_amount', 'final_amount', 'coupon',
            ),
        }),
        (_('Payment (Razorpay)'), {
            'fields': ('razorpay_order_id', 'razorpay_payment_id', 'razorpay_signature'),
            'classes': ('collapse',),
        }),
        (_('Delivery (Shiprocket)'), {
            'fields': (
                'shiprocket_order_id', 'shiprocket_shipment_id',
                'awb_number', 'tracking_url',
            ),
            'classes': ('collapse',),
        }),
    )

    inlines = [OrderItemInline]

    def final_amount_display(self, obj):
        return f'₹{obj.final_amount}'
    final_amount_display.short_description = _('Amount')

    def status_badge(self, obj):
        colors = {
            'pending': '#ffc107',
            'confirmed': '#17a2b8',
            'paid': '#28a745',
            'processing': '#007bff',
            'shipped': '#6f42c1',
            'delivered': '#28a745',
            'cancelled': '#dc3545',
            'refunded': '#6c757d',
        }
        color = colors.get(obj.status, '#6c757d')
        return format_html(
            '<span style="background:{}; color:#fff; padding:2px 8px; '
            'border-radius:4px; font-size:11px;">{}</span>',
            color, obj.get_status_display()
        )
    status_badge.short_description = _('Status')

    def email_status_badge(self, obj):
        if obj.confirmation_email_sent:
            return format_html(
                '<span style="background:#28a745; color:#fff; padding:2px 8px; '
                'border-radius:4px; font-size:11px;">✓ Sent</span>'
            )
        return format_html(
            '<span style="background:#ffc107; color:#333; padding:2px 8px; '
            'border-radius:4px; font-size:11px;">Pending</span>'
        )
    email_status_badge.short_description = _('Email')

    @admin.action(description=_('Resend order confirmation email to customer'))
    def resend_order_confirmation_email(self, request, queryset):
        from .emails import send_order_confirmation_email
        sent_count = 0
        failed_count = 0
        for order in queryset:
            if send_order_confirmation_email(order, force_resend=True):
                sent_count += 1
            else:
                failed_count += 1

        if sent_count:
            self.message_user(request, f"Successfully sent confirmation email for {sent_count} order(s).", messages.SUCCESS)
        if failed_count:
            self.message_user(request, f"Failed to send confirmation email for {failed_count} order(s). Check server logs for details.", messages.ERROR)

