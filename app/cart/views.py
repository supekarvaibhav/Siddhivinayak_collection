from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from catalog.models import ProductVariant
from .cart import Cart


@require_POST
def cart_add(request):
    """Add a variant to the cart. Expects variant_id and quantity in POST."""
    cart = Cart(request)
    variant_id = request.POST.get('variant_id')
    try:
        quantity = int(request.POST.get('quantity', 1))
        quantity = max(1, min(quantity, 99))
    except (ValueError, TypeError):
        quantity = 1

    variant = get_object_or_404(ProductVariant, id=variant_id)

    if variant.stock < 1:
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'error': str(_('This item is out of stock.'))}, status=400)
        messages.error(request, _('This item is out of stock.'))
        return redirect(request.META.get('HTTP_REFERER', 'catalog:home'))

    cart.add(variant, quantity=quantity)

    if request.headers.get('HX-Request'):
        from django.http import HttpResponse
        response = HttpResponse(
            f'''<div class="alert alert-success shadow-lg text-white" x-data="{{ show: true }}" x-show="show" x-init="setTimeout(() => show = false, 4000)">
                  <div><i class="bi bi-check-circle text-xl"></i><span>{_('Added to cart!')}</span></div>
                </div>'''
        )
        response['HX-Trigger'] = 'cartUpdated'
        return response

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({
            'success': True,
            'cart_count': len(cart),
            'message': str(_('Added to cart!')),
        })

    messages.success(request, _('Added to cart!'))
    return redirect('cart:detail')


@require_POST
def cart_update(request):
    """Update the quantity of a cart item."""
    cart = Cart(request)
    variant_id = request.POST.get('variant_id')
    try:
        quantity = int(request.POST.get('quantity', 1))
        quantity = max(1, min(quantity, 99))
    except (ValueError, TypeError):
        quantity = 1

    variant = get_object_or_404(ProductVariant, id=variant_id)
    cart.add(variant, quantity=quantity, override_quantity=True)

    if request.headers.get('HX-Request'):
        from django.template.response import TemplateResponse
        response = TemplateResponse(request, 'cart/_cart_drawer.html', {'cart': cart})
        response['HX-Trigger'] = 'cartUpdated'
        return response

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({
            'success': True,
            'cart_count': len(cart),
            'cart_total': str(cart.total_price),
        })

    return redirect('cart:detail')


@require_POST
def cart_remove(request):
    """Remove an item from the cart entirely."""
    cart = Cart(request)
    variant_id = request.POST.get('variant_id')

    variant = get_object_or_404(ProductVariant, id=variant_id)
    cart.remove(variant)

    if request.headers.get('HX-Request'):
        from django.template.response import TemplateResponse
        response = TemplateResponse(request, 'cart/_cart_drawer.html', {'cart': cart})
        response['HX-Trigger'] = 'cartUpdated'
        return response

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({
            'success': True,
            'cart_count': len(cart),
            'cart_total': str(cart.total_price),
        })

    messages.info(request, _('Item removed from cart.'))
    return redirect('cart:detail')


def cart_detail(request):
    """Display the full cart page."""
    cart = Cart(request)
    return render(request, 'cart/detail.html', {'cart': cart})

def cart_badge(request):
    """Return just the cart badge snippet for HTMX live updates."""
    # Context processor injects 'cart' automatically
    mobile = request.GET.get('mobile') == 'true'
    return render(request, 'cart/_cart_badge.html', {'mobile': mobile})

def cart_drawer(request):
    """Return just the cart drawer snippet for HTMX live updates."""
    cart = Cart(request)
    return render(request, 'cart/_cart_drawer.html', {'cart': cart})

