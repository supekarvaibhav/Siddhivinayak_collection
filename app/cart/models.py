"""
Database-backed cart models.

CartItem stores shopping cart entries in the database, tied to the user
account. This allows cart contents to persist across devices and sessions.
"""
from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class CartItem(models.Model):
    """
    A single item in a user's shopping cart.

    Tied to the user account (not the session) so the cart is accessible
    from any device the user logs in on.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='cart_items',
        verbose_name=_('user'),
    )
    variant = models.ForeignKey(
        'catalog.ProductVariant',
        on_delete=models.CASCADE,
        related_name='cart_items',
        verbose_name=_('product variant'),
    )
    quantity = models.PositiveIntegerField(
        _('quantity'), default=1,
    )
    price = models.DecimalField(
        _('unit price'), max_digits=10, decimal_places=2,
        help_text=_('Price captured at the time the item was added to the cart.'),
    )
    added_at = models.DateTimeField(_('added at'), auto_now_add=True)
    updated_at = models.DateTimeField(_('updated at'), auto_now=True)

    class Meta:
        verbose_name = _('cart item')
        verbose_name_plural = _('cart items')
        unique_together = ('user', 'variant')
        ordering = ['-added_at']

    def __str__(self):
        return f'{self.user.username} — {self.variant} × {self.quantity}'

    @property
    def total_price(self):
        return self.variant.effective_price * self.quantity
