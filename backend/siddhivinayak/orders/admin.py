from django.contrib import admin
from django.utils.html import format_html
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
        'final_amount_display', 'status_badge', 'created_at',
    )
    list_filter = ('status', 'created_at', 'state')
    search_fields = ('order_number', 'full_name', 'email', 'phone')
    date_hierarchy = 'created_at'
    readonly_fields = (
        'order_number', 'razorpay_order_id', 'razorpay_payment_id',
        'razorpay_signature', 'created_at', 'updated_at',
    )

    fieldsets = (
        (_('Order Info'), {
            'fields': ('order_number', 'user', 'status', 'created_at', 'updated_at'),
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
