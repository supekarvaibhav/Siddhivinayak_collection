"""
Order models — snapshots of purchases.

Each order captures the customer's address, payment info, and delivery details
at the time of purchase. OrderItem stores a frozen copy of product/variant info
so price changes don't affect historical orders.
"""
import uuid
from django.db import models
from django.conf import settings
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class Order(models.Model):
    """A customer's order."""

    class Status(models.TextChoices):
        PENDING = 'pending', _('Pending')
        CONFIRMED = 'confirmed', _('Confirmed')
        PAID = 'paid', _('Paid')
        PROCESSING = 'processing', _('Processing')
        SHIPPED = 'shipped', _('Shipped')
        DELIVERED = 'delivered', _('Delivered')
        CANCELLED = 'cancelled', _('Cancelled')
        REFUNDED = 'refunded', _('Refunded')

    # Auto-generated, human-readable order number (e.g. SC-20260820-A1B2)
    order_number = models.CharField(
        _('order number'), max_length=30, unique=True, editable=False,
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='orders',
        verbose_name=_('customer')
    )

    # Shipping address snapshot (frozen at order time)
    full_name = models.CharField(_('full name'), max_length=120)
    email = models.EmailField(_('email'))
    phone = models.CharField(_('phone'), max_length=15)
    address_line_1 = models.CharField(_('address line 1'), max_length=255)
    address_line_2 = models.CharField(_('address line 2'), max_length=255, blank=True)
    city = models.CharField(_('city'), max_length=100)
    state = models.CharField(_('state'), max_length=100)
    pincode = models.CharField(_('pincode'), max_length=10)

    # Financials
    total_amount = models.DecimalField(_('subtotal'), max_digits=10, decimal_places=2)
    discount_amount = models.DecimalField(
        _('discount'), max_digits=10, decimal_places=2, default=0
    )
    shipping_amount = models.DecimalField(
        _('shipping'), max_digits=10, decimal_places=2, default=0
    )
    final_amount = models.DecimalField(_('final amount'), max_digits=10, decimal_places=2)

    # Status
    status = models.CharField(
        _('status'), max_length=20,
        choices=Status.choices, default=Status.PENDING,
    )

    # Razorpay
    razorpay_order_id = models.CharField(
        _('Razorpay order ID'), max_length=100, blank=True
    )
    razorpay_payment_id = models.CharField(
        _('Razorpay payment ID'), max_length=100, blank=True
    )
    razorpay_signature = models.CharField(
        _('Razorpay signature'), max_length=255, blank=True
    )

    # Shiprocket
    shiprocket_order_id = models.CharField(
        _('Shiprocket order ID'), max_length=100, blank=True
    )
    shiprocket_shipment_id = models.CharField(
        _('Shiprocket shipment ID'), max_length=100, blank=True
    )
    awb_number = models.CharField(
        _('AWB number'), max_length=100, blank=True,
        help_text=_('Airway bill / tracking number from courier.')
    )
    tracking_url = models.URLField(_('tracking URL'), blank=True)

    # Coupon
    coupon = models.ForeignKey(
        'offers.Coupon', on_delete=models.SET_NULL,
        null=True, blank=True, verbose_name=_('coupon used')
    )

    # Email notification tracking
    confirmation_email_sent = models.BooleanField(
        _('confirmation email sent'), default=False
    )
    email_delivery_status = models.CharField(
        _('email delivery status'), max_length=255, blank=True, default='',
        help_text=_('Latest delivery status or error details for order notification.')
    )

    # Cancellation & Return tracking
    cancellation_reason = models.TextField(
        _('cancellation reason'), blank=True, default=''
    )
    cancelled_at = models.DateTimeField(
        _('cancelled at'), null=True, blank=True
    )

    created_at = models.DateTimeField(_('ordered at'), auto_now_add=True)

    updated_at = models.DateTimeField(_('last updated'), auto_now=True)

    class Meta:
        verbose_name = _('order')
        verbose_name_plural = _('orders')
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', '-created_at'], name='orders_order_user_idx'),
            models.Index(fields=['status'], name='orders_order_status_idx'),
            models.Index(fields=['razorpay_order_id'], name='orders_order_rzp_idx'),
        ]


    def __str__(self):
        return self.order_number

    def save(self, *args, **kwargs):
        if not self.order_number:
            self.order_number = self._generate_order_number()
        super().save(*args, **kwargs)

    @staticmethod
    def _generate_order_number():
        """Generate a human-readable order number: SC-YYYYMMDD-XXXX"""
        date_part = timezone.now().strftime('%Y%m%d')
        unique_part = uuid.uuid4().hex[:6].upper()
        return f'SC-{date_part}-{unique_part}'

    @property
    def full_address(self):
        parts = [self.address_line_1]
        if self.address_line_2:
            parts.append(self.address_line_2)
        parts.append(f'{self.city}, {self.state} - {self.pincode}')
        return ', '.join(parts)

    @property
    def customer_email(self):
        """Returns the customer's effective email address for notifications."""
        if self.email and self.email.strip():
            return self.email.strip()
        if self.user and getattr(self.user, 'email', None):
            return self.user.email.strip()
        return ''

    @property
    def refund_pending(self):
        return self.status == self.Status.CANCELLED and bool(self.razorpay_payment_id)

    def get_payment_status_display(self):
        if self.refund_pending:
            return _('Refund pending')
        return self.get_status_display()



class OrderItem(models.Model):
    """
    A line item in an order.
    Stores snapshot data so the order record is self-contained.
    """

    order = models.ForeignKey(
        Order, on_delete=models.CASCADE,
        related_name='items', verbose_name=_('order')
    )
    product = models.ForeignKey(
        'catalog.Product', on_delete=models.SET_NULL,
        null=True, verbose_name=_('product')
    )
    variant = models.ForeignKey(
        'catalog.ProductVariant', on_delete=models.SET_NULL,
        null=True, blank=True, verbose_name=_('variant')
    )

    # Snapshot fields (frozen at purchase time)
    product_name = models.CharField(_('product name'), max_length=300)
    variant_info = models.CharField(
        _('variant info'), max_length=100, blank=True,
        help_text=_('e.g. "L / Navy Blue"')
    )
    quantity = models.PositiveIntegerField(_('quantity'))
    unit_price = models.DecimalField(_('unit price'), max_digits=10, decimal_places=2)
    total_price = models.DecimalField(_('total price'), max_digits=10, decimal_places=2)

    class Meta:
        verbose_name = _('order item')
        verbose_name_plural = _('order items')

    def __str__(self):
        return f'{self.product_name} × {self.quantity}'


class OrderReturnRequest(models.Model):
    """
    Customer return or size exchange request for delivered orders.
    """
    class RequestType(models.TextChoices):
        RETURN = 'return', _('Return & Refund')
        EXCHANGE = 'exchange', _('Size / Color Exchange')

    class Reason(models.TextChoices):
        SIZE_TOO_SMALL = 'size_too_small', _('Size is too small')
        SIZE_TOO_LARGE = 'size_too_large', _('Size is too large')
        FABRIC_QUALITY = 'fabric_quality', _('Fabric / Quality not as expected')
        COLOR_MISMATCH = 'color_mismatch', _('Color differs from photo')
        DEFECTIVE = 'defective', _('Defective / Damaged product')
        OTHER = 'other', _('Other reason')

    class Status(models.TextChoices):
        REQUESTED = 'requested', _('Requested')
        APPROVED = 'approved', _('Approved')
        REJECTED = 'rejected', _('Rejected')
        COMPLETED = 'completed', _('Completed')

    order = models.ForeignKey(
        Order, on_delete=models.CASCADE,
        related_name='return_requests', verbose_name=_('order')
    )
    request_type = models.CharField(
        _('request type'), max_length=20,
        choices=RequestType.choices, default=RequestType.EXCHANGE
    )
    reason = models.CharField(
        _('reason'), max_length=30,
        choices=Reason.choices, default=Reason.SIZE_TOO_SMALL
    )
    details = models.TextField(_('additional details / replacement specifications'), blank=True)
    status = models.CharField(
        _('status'), max_length=20,
        choices=Status.choices, default=Status.REQUESTED
    )
    created_at = models.DateTimeField(_('requested at'), auto_now_add=True)
    resolved_at = models.DateTimeField(_('resolved at'), null=True, blank=True)
    admin_notes = models.TextField(_('admin notes'), blank=True)

    class Meta:
        verbose_name = _('return / exchange request')
        verbose_name_plural = _('return / exchange requests')
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.get_request_type_display()} for #{self.order.order_number}"

