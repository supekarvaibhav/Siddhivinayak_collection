"""
Shiprocket API utilities.
Handles authentication, shipment creation, and tracking.
"""
import logging
import requests
from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger(__name__)

SHIPROCKET_BASE_URL = 'https://apiv2.shiprocket.in/v1/external'



def get_auth_token():
    """
    Authenticate with Shiprocket and return the access token.
    Token is cached for 9 days (valid for 10 days).
    """
    token = cache.get('shiprocket_auth_token')
    if token:
        return token

    url = f'{SHIPROCKET_BASE_URL}/auth/login'
    payload = {
        'email': settings.SHIPROCKET_EMAIL,
        'password': settings.SHIPROCKET_PASSWORD,
    }
    try:
        response = requests.post(url, json=payload, timeout=15)
        response.raise_for_status()
        token = response.json().get('token')
        if token:
            # Cache for 9 days (777600 seconds)
            cache.set('shiprocket_auth_token', token, 777600)
        return token
    except requests.RequestException as e:
        logger.error(f'Shiprocket auth failed: {e}')
        return None


def _headers(token):
    return {
        'Content-Type': 'application/json',
        'Authorization': f'Bearer {token}',
    }


def create_shiprocket_order(order):
    """
    Push an order to Shiprocket for fulfillment.
    Returns (shiprocket_order_id, shipment_id) or (None, None) on failure.
    """
    token = get_auth_token()
    if not token:
        return None, None

    # Build order items payload
    items = []
    for item in order.items.all():
        items.append({
            'name': item.product_name,
            'sku': item.variant.sku if item.variant else f'PROD-{item.product_id}',
            'units': item.quantity,
            'selling_price': str(item.unit_price),
        })

    payload = {
        'order_id': order.order_number,
        'order_date': order.created_at.strftime('%Y-%m-%d %H:%M'),
        'pickup_location': 'Primary',  # Configure in Shiprocket dashboard
        'billing_customer_name': order.full_name.split()[0] if order.full_name else '',
        'billing_last_name': ' '.join(order.full_name.split()[1:]) if order.full_name else '',
        'billing_address': order.address_line_1,
        'billing_address_2': order.address_line_2,
        'billing_city': order.city,
        'billing_pincode': order.pincode,
        'billing_state': order.state,
        'billing_country': 'India',
        'billing_email': order.email,
        'billing_phone': order.phone,
        'shipping_is_billing': True,
        'order_items': items,
        'payment_method': 'Prepaid',
        'sub_total': str(order.final_amount),
        'length': 25,  # Default package dimensions in cm
        'breadth': 20,
        'height': 10,
        'weight': 0.5,  # Default weight in kg
    }

    url = f'{SHIPROCKET_BASE_URL}/orders/create/adhoc'
    try:
        response = requests.post(url, json=payload, headers=_headers(token), timeout=30)
        response.raise_for_status()
        data = response.json()
        return data.get('order_id'), data.get('shipment_id')
    except requests.RequestException as e:
        logger.error(f'Shiprocket order creation failed: {e}')
        return None, None


def get_tracking_info(shipment_id):
    """
    Fetch tracking details for a shipment.
    Returns tracking data dict or None.
    """
    token = get_auth_token()
    if not token:
        return None

    url = f'{SHIPROCKET_BASE_URL}/courier/track/shipment/{shipment_id}'
    try:
        response = requests.get(url, headers=_headers(token), timeout=15)
        response.raise_for_status()
        return response.json()
    except requests.RequestException as e:
        logger.error(f'Shiprocket tracking fetch failed: {e}')
        return None


def generate_awb(shipment_id):
    """
    Request AWB (tracking number) generation for a shipment.
    Returns the AWB number or None.
    """
    token = get_auth_token()
    if not token:
        return None

    url = f'{SHIPROCKET_BASE_URL}/courier/assign/awb'
    payload = {'shipment_id': shipment_id}
    try:
        response = requests.post(url, json=payload, headers=_headers(token), timeout=15)
        response.raise_for_status()
        data = response.json()
        return data.get('response', {}).get('data', {}).get('awb_code')
    except requests.RequestException as e:
        logger.error(f'Shiprocket AWB generation failed: {e}')
        return None
