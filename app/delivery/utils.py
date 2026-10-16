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
    }

    # Calculate total weight and use largest single-item dimensions
    _items = list(order.items.all())
    _variants = [i.variant for i in _items if i.variant]
    if _variants:
        total_weight = sum(
            float(v.weight_kg) * i.quantity
            for i, v in zip(_items, _variants)
        )
        max_length = max(v.length_cm for v in _variants)
        max_breadth = max(v.breadth_cm for v in _variants)
        total_height = sum(v.height_cm for v in _variants)
    else:
        total_weight, max_length, max_breadth, total_height = 0.5, 25, 20, 10

    payload['length'] = max_length
    payload['breadth'] = max_breadth
    payload['height'] = min(total_height, 50)   # Cap at 50cm
    payload['weight'] = round(max(total_weight, 0.1), 3)  # Min 100g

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


import re
from datetime import timedelta
from django.utils import timezone


def check_pincode_serviceability(pincode):
    """
    Validate 6-digit Indian pincode and calculate delivery timeline and serviceability.
    Maps Indian postal circles to delivery zones with realistic delivery estimates.
    """
    pincode_clean = str(pincode or '').strip()
    if not re.match(r'^[1-9][0-9]{5}$', pincode_clean):
        return {
            'success': False,
            'message': 'Please enter a valid 6-digit Indian pincode.'
        }

    # Region and delivery days mapping based on Indian postal circles (first 2 digits)
    prefix_2 = pincode_clean[:2]
    prefix_3 = pincode_clean[:3]

    zone = 'Rest of India'
    region_name = 'India'
    min_days = 4
    max_days = 6
    cod_available = True

    if prefix_2 in ['40', '41', '42', '43', '44']:
        zone = 'Maharashtra & Goa (Local Zone)'
        region_name = 'Maharashtra'
        min_days = 2
        max_days = 3
    elif prefix_2 in ['11', '12', '13']:
        zone = 'Delhi NCR (Metro)'
        region_name = 'Delhi NCR'
        min_days = 3
        max_days = 4
    elif prefix_2 in ['56']:
        zone = 'Bengaluru (Metro)'
        region_name = 'Bengaluru'
        min_days = 3
        max_days = 4
    elif prefix_2 in ['50', '51', '52', '53']:
        zone = 'Telangana & Andhra Pradesh'
        region_name = 'South India'
        min_days = 3
        max_days = 4
    elif prefix_2 in ['60', '61', '62', '63', '64']:
        zone = 'Tamil Nadu'
        region_name = 'Tamil Nadu'
        min_days = 3
        max_days = 4
    elif prefix_2 in ['38', '39']:
        zone = 'Gujarat'
        region_name = 'Gujarat'
        min_days = 3
        max_days = 4
    elif prefix_2 in ['30', '31', '32', '33', '34']:
        zone = 'Rajasthan'
        region_name = 'Rajasthan'
        min_days = 3
        max_days = 5
    elif prefix_2 in ['45', '46', '47', '48', '49']:
        zone = 'Madhya Pradesh & Chhattisgarh'
        region_name = 'Central India'
        min_days = 3
        max_days = 5
    elif prefix_2 in ['20', '21', '22', '23', '24', '25', '26', '27', '28']:
        zone = 'Uttar Pradesh & Uttarakhand'
        region_name = 'North India'
        min_days = 4
        max_days = 5
    elif prefix_2 in ['14', '15', '16', '17']:
        zone = 'Punjab & Haryana'
        region_name = 'North India'
        min_days = 3
        max_days = 5
    elif prefix_2 in ['80', '81', '82', '83', '84', '85']:
        zone = 'Bihar & Jharkhand'
        region_name = 'East India'
        min_days = 4
        max_days = 6
    elif prefix_2 in ['70', '71', '72', '73']:
        zone = 'West Bengal'
        region_name = 'East India'
        min_days = 3
        max_days = 5
    elif prefix_2 in ['67', '68', '69']:
        zone = 'Kerala'
        region_name = 'Kerala'
        min_days = 4
        max_days = 5
    elif prefix_2 in ['75', '76', '77']:
        zone = 'Odisha'
        region_name = 'Odisha'
        min_days = 4
        max_days = 6
    elif prefix_2 in ['78', '79']:
        zone = 'Assam & North East'
        region_name = 'North East'
        min_days = 5
        max_days = 7
    elif prefix_2 in ['18', '19']:
        zone = 'Jammu & Kashmir'
        region_name = 'J&K / Ladakh'
        min_days = 5
        max_days = 7
    elif prefix_3 in ['744', '682']:
        zone = 'Islands (Andaman & Lakshadweep)'
        region_name = 'Islands'
        min_days = 7
        max_days = 9

    # Calculate estimated delivery dates
    now = timezone.now()
    est_date = now + timedelta(days=max_days)
    formatted_date = est_date.strftime('%A, %d %b')

    return {
        'success': True,
        'pincode': pincode_clean,
        'zone': zone,
        'region': region_name,
        'min_days': min_days,
        'max_days': max_days,
        'estimated_date': formatted_date,
        'cod_available': cod_available,
        'free_shipping_eligible': True,
        'message': f'Delivery expected by {formatted_date}. Cash on Delivery (COD) available.'
    }

