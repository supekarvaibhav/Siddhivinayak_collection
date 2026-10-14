from django.shortcuts import render, redirect, get_object_or_404
from django.db.models import F
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils.translation import gettext_lazy as _
from django.http import JsonResponse, Http404
from django.db import transaction
from cart.cart import Cart
from .models import Order, OrderItem
from accounts.models import Address
from accounts.forms import AddressForm, GuestCheckoutForm
from offers.models import Coupon

@login_required
def checkout(request):
    """Checkout page: forces user to log in before proceeding."""
    cart = Cart(request)
    if cart.is_empty:
        messages.warning(request, _('Your cart is empty.'))
        return redirect('catalog:home')

    addresses = request.user.addresses.all() if request.user.is_authenticated else []
    coupon_discount = 0
    coupon_code = request.session.get('coupon_code')
    applied_coupon = None

    if coupon_code:
        try:
            applied_coupon = Coupon.objects.get(code=coupon_code, is_active=True)
            if applied_coupon.is_valid(cart.total_price):
                coupon_discount = applied_coupon.calculate_discount(cart.total_price)
        except Coupon.DoesNotExist:
            del request.session['coupon_code']

    shipping = 0
    final_total = cart.total_price - coupon_discount + shipping

    if request.method == 'POST':
        checkout_type = request.POST.get('checkout_type', 'account')

        if checkout_type == 'guest':
            guest_form = GuestCheckoutForm(request.POST)
            if not guest_form.is_valid():
                return render(request, 'orders/checkout.html', {
                    'cart': cart, 'addresses': addresses,
                    'address_form': AddressForm(), 'guest_form': guest_form,
                    'coupon_discount': coupon_discount,
                    'shipping': shipping, 'final_total': final_total,
                    'is_guest': True,
                })
            d = guest_form.cleaned_data
            shipping_data = {
                'full_name': d['full_name'], 'email': d['email'], 'phone': d['phone'],
                'address_line_1': d['address_line_1'], 'address_line_2': d['address_line_2'],
                'city': d['city'], 'state': d['state'], 'pincode': d['pincode']
            }
        else:
            if not request.user.is_authenticated:
                return redirect(f"{redirect('accounts:login').url}?next={redirect('orders:checkout').url}")
            address_id = request.POST.get('address_id')
            if not address_id:
                messages.error(request, _('Please select a shipping address.'))
                return redirect('orders:checkout')
            address = get_object_or_404(Address, id=address_id, user=request.user)

            # Determine customer email for order updates & invoice
            user_email = (getattr(request.user, 'email', '') or '').strip()
            form_email = (request.POST.get('account_email') or request.POST.get('email') or '').strip()
            effective_email = user_email or form_email

            if not effective_email:
                messages.error(
                    request,
                    _('Please provide an email address so we can send your order confirmation and invoice.')
                )
                return redirect('orders:checkout')

            # If user profile had no email on file, persist it to their account
            if not user_email and form_email:
                request.user.email = form_email
                request.user.save(update_fields=['email'])

            shipping_data = {
                'full_name': address.full_name,
                'email': effective_email,
                'phone': address.phone,
                'address_line_1': address.address_line_1,
                'address_line_2': address.address_line_2,
                'city': address.city,
                'state': address.state,
                'pincode': address.pincode,
            }

        from catalog.models import ProductVariant
        cart_items = list(cart)

        with transaction.atomic():
            for item in cart_items:
                try:
                    variant = ProductVariant.objects.select_for_update().get(id=item['variant'].id)
                except ProductVariant.DoesNotExist:
                    messages.error(request, _('A product in your cart is no longer available.'))
                    return redirect('cart:detail')
                if variant.stock < item['quantity']:
                    messages.error(request, _(f"Only {variant.stock} unit(s) of '{item['product'].name}' available."))
                    return redirect('cart:detail')
                
                variant.stock = F('stock') - item['quantity']
                variant.save(update_fields=['stock'])

            order = Order.objects.create(
                user=request.user if request.user.is_authenticated else None,
                total_amount=cart.total_price,
                discount_amount=coupon_discount,
                shipping_amount=shipping,
                final_amount=final_total,
                coupon=applied_coupon,
                **shipping_data,
            )
            for item in cart_items:
                OrderItem.objects.create(
                    order=order, product=item['product'], variant=item['variant'],
                    product_name=item['product'].name,
                    variant_info=f"{item['variant'].size} / {item['variant'].color}",
                    quantity=item['quantity'],
                    unit_price=item['price'], total_price=item['total_price'],
                )

        # Track guest order in session for payment security
        if not request.user.is_authenticated:
            request.session['guest_order_id'] = order.id

        if 'coupon_code' in request.session:
            del request.session['coupon_code']

        return redirect('payments:initiate', order_id=order.id)

    return render(request, 'orders/checkout.html', {
        'cart': cart, 'addresses': addresses,
        'address_form': AddressForm(),
        'guest_form': GuestCheckoutForm(),
        'coupon_discount': coupon_discount, 'coupon_code': coupon_code,
        'shipping': shipping, 'final_total': final_total,
        'is_guest': not request.user.is_authenticated,
    })


from django_ratelimit.decorators import ratelimit

@login_required
@ratelimit(key='ip', rate='20/h', method='POST', block=True)
def apply_coupon(request):
    """Apply a coupon code during checkout."""
    if request.method == 'POST':
        code = request.POST.get('coupon_code', '').strip().upper()
        cart = Cart(request)

        try:
            coupon = Coupon.objects.get(code=code, is_active=True)
            if coupon.is_valid(cart.total_price):
                request.session['coupon_code'] = code
                messages.success(request, _('Coupon applied successfully!'))
            else:
                messages.error(request, _('This coupon is not valid for your order.'))
        except Coupon.DoesNotExist:
            messages.error(request, _('Invalid coupon code.'))

    return redirect('orders:checkout')

@login_required
def remove_coupon(request):
    """Remove applied coupon."""
    if 'coupon_code' in request.session:
        del request.session['coupon_code']
        messages.info(request, _('Coupon removed.'))
    return redirect('orders:checkout')


def order_confirmation(request, order_id):
    """Order success page after payment (supports authenticated and guest checkout)."""
    order = None
    if request.user.is_authenticated:
        try:
            order = Order.objects.get(id=order_id, user=request.user)
        except Order.DoesNotExist:
            pass

    if order is None:
        guest_order_id = request.session.get('guest_order_id')
        if guest_order_id == order_id:
            order = get_object_or_404(Order, id=order_id)
        else:
            raise Http404("Order not found.")

    # Safety net: ensure confirmation email was dispatched if payment is confirmed
    if order.status == Order.Status.PAID and not getattr(order, 'confirmation_email_sent', False):
        from .emails import send_order_confirmation_email_async
        send_order_confirmation_email_async(order.id)

    return render(request, 'orders/confirmation.html', {'order': order})


@login_required
def order_detail(request, order_id):
    """View a single order's details and tracking."""
    order = get_object_or_404(
        Order.objects.prefetch_related(
            'items__product__images',
            'items__variant',
        ),
        id=order_id, user=request.user
    )
    return render(request, 'orders/detail.html', {'order': order})


@login_required
def order_history(request):
    """List all orders for the logged-in user."""
    orders = Order.objects.filter(user=request.user).prefetch_related('items').order_by('-created_at')
    return render(request, 'orders/history.html', {'orders': orders})


