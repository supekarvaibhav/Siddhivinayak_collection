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
from django_ratelimit.decorators import ratelimit
from orders.models import Order
from cart.cart import Cart
from .utils import create_razorpay_order, verify_payment_signature, get_razorpay_client
import razorpay
from .services import finalize_payment

logger = logging.getLogger(__name__)


@ratelimit(key='ip', rate='10/h', method='ALL', block=True)
def initiate_payment(request, order_id):
    """
    Create a Razorpay order and render the checkout page with
    the Razorpay checkout.js modal.
    """
    if request.user.is_authenticated:
        order = get_object_or_404(Order, id=order_id, user=request.user, status='pending')
    else:
        guest_order_id = request.session.get('guest_order_id')
        if guest_order_id != order_id:
            from django.http import Http404
            raise Http404
        order = get_object_or_404(Order, id=order_id, user__isnull=True, status='pending')

    # If order is completely free (e.g., 100% discount), bypass Razorpay
    if order.final_amount <= 0:
        finalize_payment(order)
        cart = Cart(request)
        cart.clear()
        messages.success(request, _('Order placed successfully!'))
        if request.user.is_authenticated:
            return redirect('orders:confirmation', order_id=order.id)
        else:
            if 'guest_order_id' in request.session:
                del request.session['guest_order_id']
            return redirect('catalog:home')

    try:
        rz_order = create_razorpay_order(order.final_amount, order.order_number)
        order.razorpay_order_id = rz_order['id']
        order.save(update_fields=['razorpay_order_id'])
    except Exception as e:
        from django.http import Http404
        if isinstance(e, Http404):
            raise
        logger.error(f'Razorpay order creation failed: {e}')
        messages.error(request, _('Payment initialization failed: ') + str(e))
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


@ratelimit(key='ip', rate='20/h', method='POST', block=True)
@require_POST
def payment_callback(request):
    """
    Handle the client-side callback after Razorpay checkout.js succeeds.
    Verify signature and mark order as paid.
    Supports both logged-in users and guest checkout.
    """
    razorpay_order_id = request.POST.get('razorpay_order_id')
    payment_id = request.POST.get('razorpay_payment_id')
    signature = request.POST.get('razorpay_signature')

    if not all([razorpay_order_id, payment_id, signature]):
        return HttpResponseBadRequest('Missing payment parameters.')

    # Verify order ownership: logged-in user OR guest session
    if request.user.is_authenticated:
        order = get_object_or_404(
            Order, razorpay_order_id=razorpay_order_id, user=request.user
        )
    else:
        guest_order_id = request.session.get('guest_order_id')
        if not guest_order_id:
            return HttpResponseBadRequest('Invalid session.')
        order = get_object_or_404(
            Order, razorpay_order_id=razorpay_order_id, id=guest_order_id, user__isnull=True
        )

    if verify_payment_signature(razorpay_order_id, payment_id, signature):
        order.razorpay_payment_id = payment_id
        order.razorpay_signature = signature
        order.save(update_fields=['razorpay_payment_id', 'razorpay_signature'])

        # Finalize order (deducts stock and increments coupon usage atomically)
        finalize_payment(order)

        # Clear the cart
        cart = Cart(request)
        cart.clear()

        messages.success(request, _('Payment successful! Your order has been placed.'))

        # Push to Shiprocket asynchronously — user does not wait for this
        import threading
        from delivery.utils import create_shiprocket_order

        def _push_to_shiprocket(order_id):
            """Run Shiprocket order push in a background thread."""
            from orders.models import Order as _Order
            try:
                _order = _Order.objects.get(id=order_id)
                sr_order_id, sr_shipment_id = create_shiprocket_order(_order)
                if sr_order_id:
                    _order.shiprocket_order_id = str(sr_order_id)
                    _order.shiprocket_shipment_id = str(sr_shipment_id)
                    _order.save(update_fields=['shiprocket_order_id', 'shiprocket_shipment_id'])
                    logger.info(f'Shiprocket order created for {_order.order_number}: {sr_order_id}')
            except Exception as e:
                logger.error(f'Shiprocket background push failed for order {order_id}: {e}')

        thread = threading.Thread(target=_push_to_shiprocket, args=(order.id,), daemon=True)
        thread.start()

        # Redirect: logged-in users go to confirmation page, guests go to a success URL
        if request.user.is_authenticated:
            return redirect('orders:confirmation', order_id=order.id)
        else:
            # Clean up guest session
            if 'guest_order_id' in request.session:
                del request.session['guest_order_id']
            messages.success(request, _(f'Order #{order.order_number} placed successfully!'))
            return redirect('catalog:home')
    else:
        logger.warning(f'Payment signature verification failed for order {order.order_number}')
        messages.error(request, _('Payment verification failed. Please contact support.'))
        if request.user.is_authenticated:
            return redirect('orders:detail', order_id=order.id)
        else:
            return redirect('catalog:home')


@csrf_exempt
@require_POST
@ratelimit(key='ip', rate='60/m', method='POST', block=True)
def payment_webhook(request):
    """
    Razorpay webhook endpoint for async payment verification.
    This is a backup in case the client-side callback doesn't fire.

    Security: Rejects all requests if RAZORPAY_WEBHOOK_SECRET is not configured.
    """
    try:
        webhook_secret = getattr(settings, 'RAZORPAY_WEBHOOK_SECRET', '')
        if not webhook_secret:
<<<<<<< HEAD
            logger.error('RAZORPAY_WEBHOOK_SECRET is not set in environment.')
            return HttpResponseBadRequest('Webhook secret missing')

        if webhook_secret:
            signature = request.headers.get('X-Razorpay-Signature')
            client = get_razorpay_client()
            try:
                client.utility.verify_webhook_signature(
                    request.body.decode('utf-8'), signature, webhook_secret
                )
            except razorpay.errors.SignatureVerificationError:
                logger.warning('Webhook signature verification failed.')
                return HttpResponseBadRequest('Invalid signature')
=======
            logger.warning('Webhook received but RAZORPAY_WEBHOOK_SECRET is not configured. Rejecting.')
            return JsonResponse({'status': 'error', 'message': 'Webhook not configured'}, status=403)

        signature = request.headers.get('X-Razorpay-Signature')
        if not signature:
            logger.warning('Webhook received without X-Razorpay-Signature header.')
            return HttpResponseBadRequest('Missing signature header')

        client = get_razorpay_client()
        try:
            client.utility.verify_webhook_signature(
                request.body.decode('utf-8'), signature, webhook_secret
            )
        except razorpay.errors.SignatureVerificationError:
            logger.warning('Webhook signature verification failed.')
            return HttpResponseBadRequest('Invalid signature')
>>>>>>> origin/main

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
                    order.save(update_fields=['razorpay_payment_id'])
                    
                    finalize_payment(order)
                    logger.info(f'Webhook: Order {order.order_number} marked as paid & stock deducted.')
            except Order.DoesNotExist:
                logger.error(f'Webhook: No order found for Razorpay order {razorpay_order_id}')

        return JsonResponse({'status': 'ok'})
    except Exception as e:
        logger.error(f'Webhook error: {e}')
        return JsonResponse({'status': 'error'}, status=500)

