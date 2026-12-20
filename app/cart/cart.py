"""
Shopping cart — database-backed for logged-in users, session-backed for guests.

Logged-in users:
  Items are stored in the ``CartItem`` model so the cart is visible on every
  device and survives session expiry.

Anonymous users:
  Items stay in the Django session (same behaviour as before). On login the
  ``merge_session_cart_on_login`` signal handler in ``signals.py`` moves
  session items into the database.
"""
from decimal import Decimal

from django.conf import settings

from catalog.models import ProductVariant


def delivery_charge(subtotal):
    return 0 if subtotal >= 1000 else 49


class Cart:
    """Shopping cart with transparent DB / session backend selection."""

    def __init__(self, request):
        self.request = request
        self.session = request.session
        self.user = (
            request.user if request.user.is_authenticated else None
        )

        # Session cart is always initialised (needed for anonymous users
        # and for the merge-on-login flow).
        if settings.CART_SESSION_ID not in self.session:
            self.session[settings.CART_SESSION_ID] = {}
        self._session_cart = self.session[settings.CART_SESSION_ID]

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    def _make_key(self, variant):
        """Unique key for a product-variant combination (session cart)."""
        return f'{variant.product_id}-{variant.id}'

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def add(self, variant, quantity=1, override_quantity=False):
        """
        Add a variant to the cart or update its quantity.
        If *override_quantity* is True the quantity is set directly.
        """
        if self.user:
            self._db_add(variant, quantity, override_quantity)
        else:
            self._session_add(variant, quantity, override_quantity)

    def remove(self, variant):
        """Remove a variant from the cart entirely."""
        if self.user:
            self._db_remove(variant)
        else:
            self._session_remove(variant)

    def clear(self):
        """Empty the entire cart."""
        if self.user:
            self._db_clear()
        else:
            self._session_clear()

    def save(self):
        """Mark the session as modified so Django persists it."""
        self.session.modified = True

    # ------------------------------------------------------------------
    # Iteration / length / properties
    # ------------------------------------------------------------------

    def __iter__(self):
        """
        Iterate over cart items, yielding dicts with ``key``, ``variant``,
        ``product``, ``quantity``, ``price`` and ``total_price``.
        """
        if self.user:
            yield from self._db_iter()
        else:
            yield from self._session_iter()

    def __len__(self):
        """Total number of individual items in the cart."""
        if self.user:
            return self._db_len()
        return self._session_len()

    @property
    def total_price(self):
        """Grand total of all items."""
        if self.user:
            return self._db_total()
        return self._session_total()

    @property
    def summary(self):
        """Price cart lines and delivery together for one rendering of the cart."""
        lines = list(self)
        subtotal = sum((line['total_price'] for line in lines), Decimal('0.00'))
        shipping = delivery_charge(subtotal) if lines else 0
        return {'lines': lines, 'subtotal': subtotal, 'shipping': shipping, 'total': subtotal + shipping}

    @property
    def is_empty(self):
        return len(self) == 0

    # ==================================================================
    # DATABASE backend (logged-in users)
    # ==================================================================

    def _get_db_items(self):
        """Return the queryset of CartItem rows for the current user."""
        from .models import CartItem
        return CartItem.objects.filter(user=self.user).select_related(
            'variant', 'variant__product',
        ).prefetch_related('variant__product__images')

    def _db_add(self, variant, quantity, override_quantity):
        from .models import CartItem

        item, created = CartItem.objects.get_or_create(
            user=self.user,
            variant=variant,
            defaults={
                'quantity': 0,
                'price': variant.effective_price,
            },
        )

        if override_quantity:
            item.quantity = quantity
        else:
            item.quantity += quantity

        # Refresh the stored price to the current effective price
        item.price = variant.effective_price

        # Cap at available stock
        if item.quantity > variant.stock:
            item.quantity = variant.stock

        # Remove if quantity dropped to zero or below
        if item.quantity <= 0:
            item.delete()
        else:
            item.save()

    def _db_remove(self, variant):
        from .models import CartItem
        CartItem.objects.filter(user=self.user, variant=variant).delete()

    def _db_clear(self):
        from .models import CartItem
        CartItem.objects.filter(user=self.user).delete()

    def _db_iter(self):
        for item in self._get_db_items():
            price = item.variant.effective_price
            yield {
                'key': f'{item.variant.product_id}-{item.variant_id}',
                'variant': item.variant,
                'product': item.variant.product,
                'quantity': item.quantity,
                'price': price,
                'price_at_add': item.price,
                'total_price': price * item.quantity,
            }

    def _db_len(self):
        from .models import CartItem
        from django.db.models import Sum
        result = (
            CartItem.objects.filter(user=self.user)
            .aggregate(total=Sum('quantity'))
        )
        return result['total'] or 0

    def _db_total(self):
        from .models import CartItem
        items = CartItem.objects.filter(user=self.user).select_related('variant__product')
        return sum((item.total_price for item in items), Decimal('0.00'))

    # ==================================================================
    # SESSION backend (anonymous / guest users)
    # ==================================================================

    def _session_add(self, variant, quantity, override_quantity):
        key = self._make_key(variant)
        if key not in self._session_cart:
            self._session_cart[key] = {
                'variant_id': variant.id,
                'product_id': variant.product_id,
                'quantity': 0,
                'price': str(variant.effective_price),
            }

        if override_quantity:
            self._session_cart[key]['quantity'] = quantity
        else:
            self._session_cart[key]['quantity'] += quantity

        # Cap at available stock
        if self._session_cart[key]['quantity'] > variant.stock:
            self._session_cart[key]['quantity'] = variant.stock

        # Remove if quantity is 0 or less
        if self._session_cart[key]['quantity'] <= 0:
            del self._session_cart[key]

        self.save()

    def _session_remove(self, variant):
        key = self._make_key(variant)
        if key in self._session_cart:
            del self._session_cart[key]
            self.save()

    def _session_clear(self):
        del self.session[settings.CART_SESSION_ID]
        self.save()

    def _session_iter(self):
        """
        Iterate over cart items, enriching each with variant/product objects.
        Always uses the CURRENT database price (not the frozen session price)
        to prevent price exploitation via stale sessions.
        """
        variant_ids = [item['variant_id'] for item in self._session_cart.values()]
        variants = ProductVariant.objects.filter(
            id__in=variant_ids,
        ).select_related('product').prefetch_related('product__images')
        variant_map = {v.id: v for v in variants}

        for key, item in self._session_cart.items():
            variant = variant_map.get(item['variant_id'])
            if variant:
                live_price = variant.effective_price  # Always current DB price
                yield {
                    'key': key,
                    'variant': variant,
                    'product': variant.product,
                    'quantity': item['quantity'],
                    'price': live_price,
                    'price_at_add': Decimal(item['price']),  # Keep for reference/display
                    'total_price': live_price * item['quantity'],
                }

    def _session_len(self):
        return sum(item['quantity'] for item in self._session_cart.values())

    def _session_total(self):
        """
        Grand total using LIVE database prices.
        We re-query variants here to get current effective prices.
        """
        variant_ids = [item['variant_id'] for item in self._session_cart.values()]
        variants = ProductVariant.objects.filter(
            id__in=variant_ids
        ).select_related('product')
        variant_map = {v.id: v for v in variants}

        total = Decimal('0.00')
        for item in self._session_cart.values():
            variant = variant_map.get(item['variant_id'])
            if variant:
                total += variant.effective_price * item['quantity']
        return total
