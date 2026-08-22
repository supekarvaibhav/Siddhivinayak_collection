import json
import logging
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse, HttpResponseBadRequest
from django.conf import settings
from django.contrib import messages
from django.utils.translation import gettext_lazy as _
from orders.models import Order
from cart.cart import Cart
from .utils import create_razorpay_order, verify_payment_signature

logger = logging.getLogger(__name__)


@login_required
def initiate_payment(request, order_id):
    """
    Create a Razorpay order and render the checkout page with
    the Razorpay checkout.js modal.
    """
    order = get_object_or_404(Order, id=order_id, user=request.user, status='pending')

    try:
        rz_order = create_razorpay_order(order.final_amount, order.order_number)
        order.razorpay_order_id = rz_order['id']
        order.save(update_fields=['razorpay_order_id'])
    except Exception as e:
        logger.error(f'Razorpay order creation failed: {e}')
        messages.error(request, _('Payment initialization failed. Please try again.'))
        return redirect('orders:checkout')

    context = {
        'order': order,
        'razorpay_order_id': rz_order['id'],
        'razorpay_key_id': settings.RAZORPAY_KEY_ID,
        'amount_paisa': int(order.final_amount * 100),
        'currency': 'INR',
        'store_name': 'Siddhivinayak Collection',
    }
    return render(request, 'payments/checkout.html', context)


@login_required
@require_POST
def payment_callback(request):
    """
    Handle the client-side callback after Razorpay checkout.js succeeds.
    Verify signature and mark order as paid.
    """
    razorpay_order_id = request.POST.get('razorpay_order_id')
    payment_id = request.POST.get('razorpay_payment_id')
    signature = request.POST.get('razorpay_signature')

    if not all([razorpay_order_id, payment_id, signature]):
        return HttpResponseBadRequest('Missing payment parameters.')

    order = get_object_or_404(
        Order, razorpay_order_id=razorpay_order_id, user=request.user
    )

    if verify_payment_signature(razorpay_order_id, payment_id, signature):
        order.razorpay_payment_id = payment_id
        order.razorpay_signature = signature
        order.status = Order.Status.PAID
        order.save(update_fields=[
            'razorpay_payment_id', 'razorpay_signature', 'status'
        ])

        # Deduct stock
        for item in order.items.all():
            if item.variant:
                item.variant.stock = max(0, item.variant.stock - item.quantity)
                item.variant.save(update_fields=['stock'])

        # Increment coupon usage
        if order.coupon:
            order.coupon.times_used += 1
            order.coupon.save(update_fields=['times_used'])

        # Clear the cart
        cart = Cart(request)
        cart.clear()

        # TODO: Trigger Shiprocket shipment creation here
        # from delivery.utils import create_shiprocket_shipment
        # create_shiprocket_shipment(order)

        messages.success(request, _('Payment successful! Your order has been placed.'))
        return redirect('orders:confirmation', order_id=order.id)
    else:
        logger.warning(f'Payment signature verification failed for order {order.order_number}')
        messages.error(request, _('Payment verification failed. Please contact support.'))
        return redirect('orders:detail', order_id=order.id)


@csrf_exempt
@require_POST
def payment_webhook(request):
    """
    Razorpay webhook endpoint for async payment verification.
    This is a backup in case the client-side callback doesn't fire.
    """
    try:
        payload = json.loads(request.body)
        event = payload.get('event')

        if event == 'payment.captured':
            payment_entity = payload['payload']['payment']['entity']
            razorpay_order_id = payment_entity.get('order_id')
            payment_id = payment_entity.get('id')

            try:
                order = Order.objects.get(razorpay_order_id=razorpay_order_id)
                if order.status != Order.Status.PAID:
                    order.razorpay_payment_id = payment_id
                    order.status = Order.Status.PAID
                    order.save(update_fields=['razorpay_payment_id', 'status'])
                    logger.info(f'Webhook: Order {order.order_number} marked as paid.')
            except Order.DoesNotExist:
                logger.error(f'Webhook: No order found for Razorpay order {razorpay_order_id}')

        return JsonResponse({'status': 'ok'})
    except Exception as e:
        logger.error(f'Webhook error: {e}')
        return JsonResponse({'status': 'error'}, status=500)
