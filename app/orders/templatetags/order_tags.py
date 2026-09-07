from django import template

register = template.Library()

@register.filter
def order_badge_color(status):
    """
    Maps order status strings to Bootstrap badge context colors.
    """
    mapping = {
        'pending': 'warning',
        'confirmed': 'info',
        'paid': 'info',
        'processing': 'primary',
        'shipped': 'primary',
        'delivered': 'success',
        'cancelled': 'danger',
        'refunded': 'secondary',
    }
    return mapping.get(status, 'secondary')
