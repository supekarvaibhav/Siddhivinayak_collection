"""
Custom user model and address book for Siddhivinayak Collection.

Uses AbstractUser so we keep all of Django's auth machinery while adding
phone number and language preference. Addresses are stored per-user for
quick checkout.
"""
from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils.translation import gettext_lazy as _


class User(AbstractUser):
    """Extended user with phone and language preference."""

    phone = models.CharField(
        _('phone number'), max_length=15, blank=True,
        help_text=_('Mobile number for order updates and OTP verification.')
    )
    LANGUAGE_CHOICES = [
        ('en', _('English')),
        ('mr', _('मराठी')),
    ]
    preferred_language = models.CharField(
        _('preferred language'), max_length=2,
        choices=LANGUAGE_CHOICES, default='en',
        help_text=_('Language for emails and notifications.')
    )

    class Meta:
        verbose_name = _('user')
        verbose_name_plural = _('users')

    def __str__(self):
        return self.get_full_name() or self.username


class Address(models.Model):
    """Shipping address book — each user can save multiple addresses."""

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='addresses',
        verbose_name=_('user')
    )
    full_name = models.CharField(_('full name'), max_length=120)
    phone = models.CharField(_('phone'), max_length=15)
    address_line_1 = models.CharField(_('address line 1'), max_length=255)
    address_line_2 = models.CharField(
        _('address line 2'), max_length=255, blank=True
    )
    city = models.CharField(_('city'), max_length=100)
    state = models.CharField(_('state'), max_length=100)
    pincode = models.CharField(_('pincode'), max_length=10)
    is_default = models.BooleanField(_('default address'), default=False)

    class Meta:
        verbose_name = _('address')
        verbose_name_plural = _('addresses')
        ordering = ['-is_default', '-id']

    def __str__(self):
        return f'{self.full_name}, {self.city} - {self.pincode}'

    def save(self, *args, **kwargs):
        """
        Ensure only one default address per user.
        Wrapped in transaction.atomic() to prevent race conditions
        where two simultaneous saves could create multiple defaults.
        """
        from django.db import transaction
        with transaction.atomic():
            if self.is_default:
                # Select for update to lock competing transactions
                Address.objects.select_for_update().filter(
                    user=self.user, is_default=True
                ).exclude(pk=self.pk).update(is_default=False)
            super().save(*args, **kwargs)

    @property
    def full_address(self):
        """Return formatted full address string."""
        parts = [self.address_line_1]
        if self.address_line_2:
            parts.append(self.address_line_2)
        parts.append(f'{self.city}, {self.state} - {self.pincode}')
        return ', '.join(parts)


class Wishlist(models.Model):
    """User's wishlist — stores products they want to buy later."""

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='wishlist',
        verbose_name=_('user')
    )
    product = models.ForeignKey(
        'catalog.Product', on_delete=models.CASCADE,
        related_name='wishlisted_by', verbose_name=_('product')
    )
    added_at = models.DateTimeField(_('added at'), auto_now_add=True)

    class Meta:
        verbose_name = _('wishlist item')
        verbose_name_plural = _('wishlist items')
        unique_together = ('user', 'product')
        ordering = ['-added_at']

    def __str__(self):
        return f'{self.user.username} → {self.product.name}'
