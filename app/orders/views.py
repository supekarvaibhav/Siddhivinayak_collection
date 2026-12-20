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

    # Delivery charges: Rs.49 for orders below Rs.1000, free otherwise
    FREE_DELIVERY_THRESHOLD = 1000
    DELIVERY_CHARGE = 49
    subtotal_after_discount = cart.total_price - coupon_discount
    shipping = 0 if subtotal_after_discount >= FREE_DELIVERY_THRESHOLD else DELIVERY_CHARGE
    final_total = subtotal_after_discount + shipping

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
            # Lock overlapping carts in the same order and validate every line
            # before changing stock. A redirect exits atomic() normally.
            variant_ids = [item['variant'].pk for item in cart_items]
            variants = ProductVariant.objects.select_for_update(of=('self',)).filter(
                pk__in=variant_ids, product__is_active=True,
            ).order_by('pk')
            locked = {variant.pk: variant for variant in variants}
            if not locked or len(locked) != len(cart_items):
                messages.error(request, _('A product in your cart is no longer available.'))
                return redirect('cart:detail')

            for item in cart_items:
                variant = locked[item['variant'].pk]
                if not 0 < item['quantity'] <= variant.stock:
                    messages.error(request, _("Only %(stock)s unit(s) of '%(product)s' available.") % {
                        'stock': variant.stock, 'product': item['product'].name,
                    })
                    return redirect('cart:detail')
                variant.stock -= item['quantity']

            ProductVariant.objects.bulk_update(locked.values(), ['stock'])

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


from django.contrib.admin.views.decorators import staff_member_required
from django.views.decorators.http import require_POST
from .models import OrderReturnRequest
from catalog.models import ProductVariant


def order_invoice(request, order_id):
    """
    Render a printable, official GST-compliant tax invoice.
    Accessible by the order owner, guest session, or staff.
    """
    if request.user.is_staff:
        order = get_object_or_404(Order, id=order_id)
    elif request.user.is_authenticated:
        order = get_object_or_404(Order, id=order_id, user=request.user)
    else:
        guest_order_id = request.session.get('guest_order_id')
        if guest_order_id != order_id:
            raise Http404("Order not found.")
        order = get_object_or_404(Order, id=order_id, user__isnull=True)

    items = order.items.select_related('variant', 'product').all()
    # Calculate tax breakdown (assuming 5% GST inclusive: 2.5% CGST + 2.5% SGST)
    final_float = float(order.final_amount)
    taxable_amount = round(final_float / 1.05, 2)
    tax_total = round(final_float - taxable_amount, 2)
    cgst = round(tax_total / 2.0, 2)
    sgst = round(tax_total - cgst, 2)

    return render(request, 'orders/invoice.html', {
        'order': order,
        'items': items,
        'taxable_amount': taxable_amount,
        'cgst': cgst,
        'sgst': sgst,
        'store_name': 'Siddhivinayak Collection',
        'store_tagline': 'Premium Ethnic Wear & Fashion',
        'store_address': 'Shop No. 4, Ground Floor, Laxmi Complex, Opp. Market Yard, Latur, Maharashtra 413512',
        'store_gstin': '27ABCDE1234F1Z5',
        'store_phone': '+91 9403552121',
        'store_email': 'support@siddhivinayakcollection.com',
    })


@staff_member_required
def order_packing_slip(request, order_id):
    """
    Render a single-page warehouse dispatch packing slip for picking and packaging.
    """
    order = get_object_or_404(
        Order.objects.prefetch_related('items__variant', 'items__product'),
        id=order_id
    )
    return render(request, 'orders/packing_slip.html', {
        'order': order,
        'items': order.items.all(),
    })


@login_required
@require_POST
def cancel_order(request, order_id):
    """
    Allow customer to cancel their order if status is pending, paid, or confirmed.
    Safely restores inventory atomically.
    """
    order = get_object_or_404(Order, id=order_id, user=request.user)

    cancellable_statuses = [Order.Status.PENDING, Order.Status.PAID, Order.Status.CONFIRMED]
    if order.status not in cancellable_statuses:
        messages.error(
            request,
            _('This order cannot be cancelled as it has already been processed or shipped.')
        )
        return redirect('orders:detail', order_id=order.id)

    reason = request.POST.get('cancellation_reason', '').strip()
    if not reason:
        reason = _('Cancelled by customer')

    from django.utils import timezone
    with transaction.atomic():
        # Restore stock for each item in order
        for item in order.items.select_related('variant'):
            if item.variant:
                ProductVariant.objects.filter(id=item.variant.id).update(stock=F('stock') + item.quantity)

        order.status = Order.Status.CANCELLED
        order.cancellation_reason = reason
        order.cancelled_at = timezone.now()
        order.save(update_fields=['status', 'cancellation_reason', 'cancelled_at'])

    messages.success(request, _('Your order has been successfully cancelled and your reserved items have been restocked.'))
    return redirect('orders:detail', order_id=order.id)


@login_required
@require_POST
def request_return(request, order_id):
    """
    Submit a return or size exchange request for a delivered order.
    """
    order = get_object_or_404(Order, id=order_id, user=request.user)

    if order.status != Order.Status.DELIVERED:
        messages.error(request, _('Return or exchange requests can only be placed for delivered orders.'))
        return redirect('orders:detail', order_id=order.id)

    # Check existing open request
    if order.return_requests.filter(status__in=['requested', 'approved']).exists():
        messages.warning(request, _('You already have an active return/exchange request for this order.'))
        return redirect('orders:detail', order_id=order.id)

    req_type = request.POST.get('request_type', 'exchange')
    if req_type not in ['return', 'exchange']:
        req_type = 'exchange'

    # Check if all products in the order support the requested action
    order_items_with_product = order.items.select_related('product').all()
    if req_type == 'return':
        non_returnable = [item.product_name for item in order_items_with_product
                          if item.product and not item.product.is_returnable]
        if non_returnable:
            names = ', '.join(non_returnable)
            messages.error(request, _('The following items are non-returnable: ') + names)
            return redirect('orders:detail', order_id=order.id)
    elif req_type == 'exchange':
        non_exchangeable = [item.product_name for item in order_items_with_product
                            if item.product and not item.product.is_exchangeable]
        if non_exchangeable:
            names = ', '.join(non_exchangeable)
            messages.error(request, _('The following items are non-exchangeable: ') + names)
            return redirect('orders:detail', order_id=order.id)

    reason = request.POST.get('reason', 'size_too_small')
    details = request.POST.get('details', '').strip()

    OrderReturnRequest.objects.create(
        order=order,
        request_type=req_type,
        reason=reason,
        details=details,
        status=OrderReturnRequest.Status.REQUESTED
    )

    messages.success(
        request,
        _('Your return/exchange request has been received! Our support team will contact you within 24 hours.')
    )
    return redirect('orders:detail', order_id=order.id)



