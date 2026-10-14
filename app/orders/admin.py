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
        'order_number', 'full_name', 'customer_email_display', 'phone', 'city',
        'final_amount_display', 'status_badge', 'email_status_badge', 'created_at',
    )
    list_filter = ('status', 'confirmation_email_sent', 'created_at', 'state')
    search_fields = ('order_number', 'full_name', 'email', 'phone')
    date_hierarchy = 'created_at'
    readonly_fields = (
        'order_number', 'confirmation_email_sent', 'email_delivery_status', 'email_actions',
        'razorpay_order_id', 'razorpay_payment_id', 'razorpay_signature', 'created_at', 'updated_at',
    )
    actions = ['resend_order_confirmation_email']

    fieldsets = (
        (_('Order Info'), {
            'fields': (
                'order_number', 'user', 'status',
                'confirmation_email_sent', 'email_delivery_status', 'email_actions',
                'created_at', 'updated_at',
            ),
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

    def get_urls(self):
        from django.urls import path
        urls = super().get_urls()
        custom_urls = [
            path(
                '<int:order_id>/send-email/',
                self.admin_site.admin_view(self.trigger_send_email_view),
                name='orders_order_send_email',
            ),
        ]
        return custom_urls + urls

    def trigger_send_email_view(self, request, order_id):
        from django.shortcuts import redirect
        from .emails import send_order_confirmation_email
        try:
            order = Order.objects.get(id=order_id)
            success, msg = send_order_confirmation_email(order, force_resend=True)
            if success:
                self.message_user(request, f"Order #{order.order_number}: {msg}", messages.SUCCESS)
            else:
                self.message_user(request, f"Order #{order.order_number}: {msg}", messages.ERROR)
        except Order.DoesNotExist:
            self.message_user(request, "Order not found.", messages.ERROR)
        return redirect('admin:orders_order_change', order_id)

    def email_actions(self, obj):
        if not obj or not obj.id:
            return "-"
        from django.urls import reverse
        url = reverse('admin:orders_order_send_email', args=[obj.id])
        return format_html(
            '<a class="button" href="{}" style="background:#BC187F; color:#fff; font-weight:600; '
            'padding:6px 14px; border-radius:6px; text-decoration:none; display:inline-block;">'
            '✉ Resend Confirmation Email Now</a>'
            '<p style="color:#666; font-size:12px; margin-top:6px;">Status: <strong>{}</strong></p>',
            url,
            obj.email_delivery_status or ("Sent" if obj.confirmation_email_sent else "Pending")
        )
    email_actions.short_description = _('Email Action')

    def customer_email_display(self, obj):
        email = obj.customer_email
        if email:
            return email
        return format_html(
            '<span style="color:#dc3545; font-weight:700; font-size:11px;">⚠ No Email</span>'
        )
    customer_email_display.short_description = _('Customer Email')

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
            title = obj.email_delivery_status or "Email sent successfully"
            return format_html(
                '<span style="background:#28a745; color:#fff; padding:2px 8px; '
                'border-radius:4px; font-size:11px; cursor:help;" title="{}">✓ Sent</span>',
                title
            )
        if obj.email_delivery_status and 'failed' in obj.email_delivery_status.lower():
            return format_html(
                '<span style="background:#dc3545; color:#fff; padding:2px 8px; '
                'border-radius:4px; font-size:11px; cursor:help;" title="{}">✗ Failed</span>',
                obj.email_delivery_status
            )
        return format_html(
            '<span style="background:#ffc107; color:#333; padding:2px 8px; '
            'border-radius:4px; font-size:11px;">Pending</span>'
        )
    email_status_badge.short_description = _('Email')

    @admin.action(description=_('Resend order confirmation email to customer'))
    def resend_order_confirmation_email(self, request, queryset):
        from .emails import send_order_confirmation_email
        for order in queryset:
            success, msg = send_order_confirmation_email(order, force_resend=True)
            if success:
                self.message_user(
                    request,
                    f"Order #{order.order_number}: {msg}",
                    messages.SUCCESS
                )
            else:
                self.message_user(
                    request,
                    f"Order #{order.order_number}: {msg}",
                    messages.ERROR
                )

