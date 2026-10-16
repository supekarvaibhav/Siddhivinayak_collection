from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.utils.translation import gettext_lazy as _
from orders.models import Order
from .utils import get_tracking_info


@login_required
def track_order(request, order_id):
    """Display tracking timeline for an order."""
    order = get_object_or_404(Order, id=order_id, user=request.user)
    tracking_data = None

    if order.shiprocket_shipment_id:
        tracking_data = get_tracking_info(order.shiprocket_shipment_id)

    return render(request, 'delivery/tracking.html', {
        'order': order,
        'tracking_data': tracking_data,
    })


from django.http import JsonResponse
from .utils import check_pincode_serviceability


def check_pincode(request):
    """API endpoint to check pincode delivery serviceability."""
    pincode = request.GET.get('pincode') or request.POST.get('pincode')
    result = check_pincode_serviceability(pincode)
    return JsonResponse(result)

