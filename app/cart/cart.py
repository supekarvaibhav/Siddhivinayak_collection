"""
Session-based shopping cart.

The cart stores items in the Django session as a dictionary keyed by
"product_id-variant_id". Each entry holds the variant ID, quantity,
and the price at the time of adding (so price changes don't surprise
the user mid-session).
"""
from decimal import Decimal
from django.conf import settings
from catalog.models import ProductVariant


class Cart:
    """Shopping cart backed by Django sessions."""

    def __init__(self, request):
        self.session = request.session
        cart = self.session.get(settings.CART_SESSION_ID)
        if not cart:
            cart = self.session[settings.CART_SESSION_ID] = {}
        self.cart = cart

    def _make_key(self, variant):
        """Unique key for a product-variant combination."""
        return f'{variant.product_id}-{variant.id}'

    def add(self, variant, quantity=1, override_quantity=False):
        """
        Add a variant to the cart or update its quantity.
        If override_quantity is True, set quantity directly instead of adding.
        """
        key = self._make_key(variant)
        if key not in self.cart:
            self.cart[key] = {
                'variant_id': variant.id,
                'product_id': variant.product_id,
                'quantity': 0,
                'price': str(variant.effective_price),
            }

        if override_quantity:
            self.cart[key]['quantity'] = quantity
        else:
            self.cart[key]['quantity'] += quantity

        # Cap at available stock
        if self.cart[key]['quantity'] > variant.stock:
            self.cart[key]['quantity'] = variant.stock

        # Remove if quantity is 0 or less
        if self.cart[key]['quantity'] <= 0:
            del self.cart[key]

        self.save()

    def remove(self, variant):
        """Remove a variant from the cart entirely."""
        key = self._make_key(variant)
        if key in self.cart:
            del self.cart[key]
            self.save()

    def save(self):
        """Mark the session as modified so Django persists it."""
        self.session.modified = True

    def clear(self):
        """Empty the entire cart."""
        del self.session[settings.CART_SESSION_ID]
        self.save()

    def __iter__(self):
        """
        Iterate over cart items, enriching each with variant/product objects.
        Always uses the CURRENT database price (not the frozen session price)
        to prevent price exploitation via stale sessions.
        """
        variant_ids = [item['variant_id'] for item in self.cart.values()]
        variants = ProductVariant.objects.filter(
            id__in=variant_ids
        ).select_related('product').prefetch_related('product__images')
        variant_map = {v.id: v for v in variants}

        for key, item in self.cart.items():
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

    def __len__(self):
        """Total number of items in the cart."""
        return sum(item['quantity'] for item in self.cart.values())

    @property
    def total_price(self):
        """
        Grand total using LIVE database prices.
        We re-query variants here to get current effective prices.
        """
        variant_ids = [item['variant_id'] for item in self.cart.values()]
        variants = ProductVariant.objects.filter(
            id__in=variant_ids
        ).select_related('product')
        variant_map = {v.id: v for v in variants}

        total = Decimal('0.00')
        for item in self.cart.values():
            variant = variant_map.get(item['variant_id'])
            if variant:
                total += variant.effective_price * item['quantity']
        return total

    @property
    def is_empty(self):
        return len(self.cart) == 0
