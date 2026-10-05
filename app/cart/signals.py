"""
Cart signals — merge session cart into the database on login.

When a user logs in, any items that were added to the session-based cart
(e.g. if they were browsing anonymously before logging in) are moved into
the database-backed cart so they appear on every device.
"""
from decimal import Decimal

from django.conf import settings
from django.contrib.auth.signals import user_logged_in
from django.dispatch import receiver

from catalog.models import ProductVariant


@receiver(user_logged_in)
def merge_session_cart_on_login(sender, request, user, **kwargs):
    """
    On login, transfer any session cart items into the user's DB cart,
    then clear the session cart.
    """
    session_cart = request.session.get(settings.CART_SESSION_ID)
    if not session_cart:
        return

    from .models import CartItem  # late import to avoid circular refs

    for _key, item_data in session_cart.items():
        variant_id = item_data.get('variant_id')
        if not variant_id:
            continue

        try:
            variant = ProductVariant.objects.get(id=variant_id)
        except ProductVariant.DoesNotExist:
            continue

        quantity = item_data.get('quantity', 0)
        if quantity <= 0:
            continue

        db_item, created = CartItem.objects.get_or_create(
            user=user,
            variant=variant,
            defaults={
                'quantity': quantity,
                'price': Decimal(item_data.get('price', str(variant.effective_price))),
            },
        )

        if not created:
            # Item already exists in DB cart — add the session quantity
            db_item.quantity += quantity
            # Cap at available stock
            if db_item.quantity > variant.stock:
                db_item.quantity = variant.stock
            db_item.save()

    # Clear session cart after merge
    del request.session[settings.CART_SESSION_ID]
    request.session.modified = True
