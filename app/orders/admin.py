from django.contrib import admin
from django.utils.html import format_html
from django.contrib import messages
from django.utils.translation import gettext_lazy as _
from .models import Order, OrderItem, OrderReturnRequest



class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ('product_name', 'variant_info', 'quantity', 'unit_price', 'total_price')
    fields = ('product_name', 'variant_info', 'quantity', 'unit_price', 'total_price')

    def has_add_permission(self, request, obj=None):
        return False


class OrderReturnRequestInline(admin.TabularInline):
    model = OrderReturnRequest
    extra = 0
    readonly_fields = ('request_type', 'reason', 'details', 'status', 'created_at')

    def has_add_permission(self, request, obj=None):
        return False


class CancellationRefundFilter(admin.SimpleListFilter):
    title = _('Cancellation refunds')
    parameter_name = 'refund_review'

    def lookups(self, request, model_admin):
        return (
            ('pending', _('Refund pending')),
            ('missing', _('Cancelled without a payment ID')),
            ('refunded', _('Refunded')),
        )

    def queryset(self, request, queryset):
        if self.value() == 'pending':
            return queryset.filter(status=Order.Status.CANCELLED).exclude(razorpay_payment_id='')
        if self.value() == 'missing':
            return queryset.filter(status=Order.Status.CANCELLED, razorpay_payment_id='')
        if self.value() == 'refunded':
            return queryset.filter(status=Order.Status.REFUNDED, cancelled_at__isnull=False)
        return queryset


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        'order_number', 'full_name', 'customer_email_display', 'phone', 'city',
        'final_amount_display', 'status_badge', 'email_status_badge', 'email_action_button', 'created_at',
    )
    list_filter = (CancellationRefundFilter, 'status', 'confirmation_email_sent', 'created_at', 'state')
    search_fields = ('order_number', 'full_name', 'email', 'phone', 'razorpay_payment_id', 'razorpay_order_id')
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
                'cancellation_reason', 'cancelled_at',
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

    inlines = [OrderItemInline, OrderReturnRequestInline]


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
            self.message_user(request, "Order not found in database.", messages.ERROR)

        next_url = request.GET.get('next')
        if next_url:
            return redirect(next_url)
        return redirect('admin:orders_order_change', order_id)

    def email_action_button(self, obj):
        """Action button displayed directly inside the orders list table."""
        if not obj or not obj.id:
            return "-"
        from django.urls import reverse
        send_url = reverse('admin:orders_order_send_email', args=[obj.id])
        full_url = f"{send_url}?next=/admin/orders/order/"

        if obj.confirmation_email_sent:
            return format_html(
                '<a href="{}" class="button btn btn-sm" style="background:#C8426A; color:#ffffff !important; '
                'font-weight:600; padding:4px 10px; border-radius:6px; text-decoration:none; display:inline-block; '
                'font-size:11px; white-space:nowrap; border:1px solid #A83256;" title="Resend email to customer">'
                '✉ Resend Email</a>',
                full_url,
            )
        else:
            return format_html(
                '<a href="{}" class="button btn btn-sm" style="background:#28a745; color:#ffffff !important; '
                'font-weight:700; padding:4px 10px; border-radius:6px; text-decoration:none; display:inline-block; '
                'font-size:11px; white-space:nowrap; border:1px solid #1e7e34; box-shadow:0 2px 4px rgba(40,167,69,0.3);" '
                'title="Send confirmation email now">'
                '✉ Send Email Now</a>',
                full_url,
            )
    email_action_button.short_description = _('Send Email')

    def email_actions(self, obj):
        """Action button displayed inside the order detail/edit form."""
        if not obj or not obj.id:
            return "-"
        from django.urls import reverse
        url = reverse('admin:orders_order_send_email', args=[obj.id])
        return format_html(
            '<div style="background:#FAF4F7; border:1px solid #EDD8E6; padding:12px; border-radius:8px; margin-top:4px;">'
            '<a class="button btn" href="{}" style="background:#C8426A; color:#ffffff !important; font-weight:700; '
            'padding:8px 16px; border-radius:6px; text-decoration:none; display:inline-block; font-size:13px; '
            'box-shadow:0 2px 6px rgba(200,66,106,0.25);">'
            '✉ Resend Confirmation Email Now</a>'
            '<div style="color:#555; font-size:12px; margin-top:8px;">'
            'Current Status: <strong style="color:#2D1B28;">{}</strong>'
            '</div>'
            '</div>',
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
            color, _('Cancelled · Refund pending') if obj.refund_pending else obj.get_status_display()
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


@admin.register(OrderReturnRequest)
class OrderReturnRequestAdmin(admin.ModelAdmin):
    list_display = ('id', 'order_link', 'customer_name', 'request_type_badge', 'reason_display', 'status_badge', 'created_at')
    list_filter = ('status', 'request_type', 'reason', 'created_at')
    search_fields = ('order__order_number', 'order__full_name', 'details')


    def order_link(self, obj):
        from django.urls import reverse
        url = reverse('admin:orders_order_change', args=[obj.order_id])
        return format_html('<a href="{}" style="font-weight:bold; color:#B03258;">#{}</a>', url, obj.order.order_number)
    order_link.short_description = _('Order')

    def customer_name(self, obj):
        return obj.order.full_name
    customer_name.short_description = _('Customer')

    def request_type_badge(self, obj):
        color = '#1D4ED8' if obj.request_type == 'exchange' else '#B91C1C'
        bg = '#DBEAFE' if obj.request_type == 'exchange' else '#FEE2E2'
        return format_html('<span style="color:{}; background:{}; padding:2px 8px; border-radius:10px; font-weight:bold; font-size:11px;">{}</span>', color, bg, obj.get_request_type_display())
    request_type_badge.short_description = _('Type')

    def reason_display(self, obj):
        return obj.get_reason_display()
    reason_display.short_description = _('Reason')

    def status_badge(self, obj):
        colors = {
            'requested': ('#B45309', '#FEF3C7'),
            'approved': ('#047857', '#D1FAE5'),
            'rejected': ('#B91C1C', '#FEE2E2'),
            'completed': ('#374151', '#F3F4F6'),
        }
        text_color, bg_color = colors.get(obj.status, ('#374151', '#F3F4F6'))
        return format_html(
            '<span style="color:{}; background:{}; padding:3px 10px; border-radius:12px; font-weight:bold; font-size:11px;">{}</span>',
            text_color, bg_color, obj.get_status_display()
        )
    status_badge.short_description = _('Status')


