"""
Offers models — homepage banners and coupon codes.

Banners are fully manageable by the client via Django admin.
Coupons support percentage and fixed-amount discounts with
date range and minimum order validation.
"""
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class BannerManager(models.Manager):
    def active(self):
        """Return banners that are currently active and within date range."""
        now = timezone.now()
        return self.filter(is_active=True).filter(
            models.Q(start_date__isnull=True) | models.Q(start_date__lte=now),
            models.Q(end_date__isnull=True) | models.Q(end_date__gte=now),
        ).order_by('display_order')


class Banner(models.Model):
    """
    Homepage banner/slider image.
    The client can add, remove, and reorder these from Django admin
    without any code changes.
    """

    title = models.CharField(
        _('title'), max_length=200, blank=True,
        help_text=_('Internal label (not shown to customers).')
    )
    image = models.ImageField(
        _('banner image'), upload_to='banners/',
        help_text=_('Recommended: 1920×600 px, JPG or WebP.')
    )
    image_mobile = models.ImageField(
        _('mobile banner'), upload_to='banners/mobile/', blank=True,
        help_text=_('Optional mobile-optimized image. 800×600 px.')
    )
    link_url = models.URLField(
        _('link URL'), blank=True,
        help_text=_('Where the banner links to when clicked (optional).')
    )
    is_active = models.BooleanField(_('active'), default=True)
    display_order = models.PositiveIntegerField(_('display order'), default=0)
    start_date = models.DateTimeField(
        _('start date'), null=True, blank=True,
        help_text=_('Banner starts showing at this date. Leave blank for immediate.')
    )
    end_date = models.DateTimeField(
        _('end date'), null=True, blank=True,
        help_text=_('Banner stops showing after this date. Leave blank for no end.')
    )

    objects = BannerManager()

    class Meta:
        verbose_name = _('banner')
        verbose_name_plural = _('banners')
        ordering = ['display_order']

    def __str__(self):
        return self.title or f'Banner #{self.pk}'


class Coupon(models.Model):
    """Discount coupon code for checkout."""

    class DiscountType(models.TextChoices):
        PERCENTAGE = 'percentage', _('Percentage')
        FIXED = 'fixed', _('Fixed Amount')

    code = models.CharField(
        _('coupon code'), max_length=30, unique=True,
        help_text=_('Uppercase code customers enter at checkout.')
    )
    discount_type = models.CharField(
        _('discount type'), max_length=10,
        choices=DiscountType.choices, default=DiscountType.PERCENTAGE,
    )
    discount_value = models.DecimalField(
        _('discount value'), max_digits=10, decimal_places=2,
        help_text=_('Percentage (e.g. 10 for 10%) or fixed amount in ₹.')
    )
    min_order_value = models.DecimalField(
        _('minimum order value'), max_digits=10, decimal_places=2,
        null=True, blank=True,
        help_text=_('Coupon only works above this order amount.')
    )
    max_discount_amount = models.DecimalField(
        _('max discount (₹)'), max_digits=10, decimal_places=2,
        null=True, blank=True,
        help_text=_('Cap on discount for percentage coupons.')
    )
    valid_from = models.DateTimeField(_('valid from'))
    valid_to = models.DateTimeField(_('valid until'))
    usage_limit = models.PositiveIntegerField(
        _('usage limit'), null=True, blank=True,
        help_text=_('Max number of times this coupon can be used. Leave blank for unlimited.')
    )
    times_used = models.PositiveIntegerField(_('times used'), default=0)
    is_active = models.BooleanField(_('active'), default=True)

    class Meta:
        verbose_name = _('coupon')
        verbose_name_plural = _('coupons')
        ordering = ['-valid_from']

    def __str__(self):
        if self.discount_type == self.DiscountType.PERCENTAGE:
            return f'{self.code} ({self.discount_value}% off)'
        return f'{self.code} (₹{self.discount_value} off)'

    def is_valid(self, order_total=None):
        """Check if the coupon is currently valid."""
        now = timezone.now()
        if not self.is_active:
            return False
        if now < self.valid_from or now > self.valid_to:
            return False
        if self.usage_limit and self.times_used >= self.usage_limit:
            return False
        if self.min_order_value and order_total and order_total < self.min_order_value:
            return False
        return True

    def calculate_discount(self, order_total):
        """Calculate the discount amount for a given order total."""
        if self.discount_type == self.DiscountType.PERCENTAGE:
            discount = order_total * (self.discount_value / 100)
            if self.max_discount_amount:
                discount = min(discount, self.max_discount_amount)
        else:
            discount = min(self.discount_value, order_total)
        return round(discount, 2)
