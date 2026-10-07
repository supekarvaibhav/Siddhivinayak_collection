"""
cloudinary_extras.py
~~~~~~~~~~~~~~~~~~~~
Custom template tags for injecting Cloudinary delivery transformations
into image URLs at render time — without touching what's stored in the DB.

Usage in templates:
    {% load cloudinary_extras %}

    {# Thumbnail (product cards / listings): 600px wide, auto format+quality #}
    <img src="{% cloudinary_url product.primary_image.image.url 'thumbnail' %}" ...>

    {# Full-size (product detail page hero): 1200px wide #}
    <img src="{% cloudinary_url product.primary_image.image.url 'full' %}" ...>

    {# Tiny thumbnail (cart, wishlist): 300px wide #}
    <img src="{% cloudinary_url product.primary_image.image.url 'cart' %}" ...>

How it works
------------
Cloudinary URLs look like:
  https://res.cloudinary.com/<cloud>/image/upload/v<ver>/<public_id>

We inject a transformation string right after `/upload/`:
  https://res.cloudinary.com/<cloud>/image/upload/f_auto,q_auto,w_600,c_limit/v<ver>/<public_id>

Cloudinary then:
  1. Serves WebP to Chrome/modern Safari, AVIF where supported, JPEG fallback
     for very old browsers — all automatically via `f_auto`.
  2. Compresses intelligently with `q_auto` (AI-based, visually lossless).
  3. Resizes to the requested width without cropping.

This is pure URL manipulation — no extra API calls, no extra cost.
"""

import re
from django import template

register = template.Library()

# ---------------------------------------------------------------------------
# Presets — tweak widths here to suit your design
# ---------------------------------------------------------------------------
PRESETS = {
    # Product listing cards — images are ~300-400 px wide on desktop
    'thumbnail': 'f_auto,q_auto,w_600,c_limit',
    # Product detail hero image — left half of a 2-col layout on large screens
    'full':      'f_auto,q_auto,w_1200,c_limit',
    # Cart / wishlist sidebar thumbnails
    'cart':      'f_auto,q_auto,w_300,c_limit',
    # Category banners / homepage hero
    'banner':    'f_auto,q_auto,w_1600,c_limit',
    # Mobile hero banners
    'mobile_banner': 'f_auto,q_auto,w_800,c_limit',
}

# Matches the /upload/ segment so we can inject params after it
_UPLOAD_RE = re.compile(r'(/upload/)')


@register.simple_tag
def cloudinary_url(url, preset='thumbnail'):
    """
    Inject Cloudinary delivery transformation parameters into a URL.

    Args:
        url    (str): The raw Cloudinary URL from `image.url`.
        preset (str): One of 'thumbnail', 'full', 'cart', 'banner'.

    Returns:
        str: Optimised Cloudinary URL, or the original URL unchanged if it
             is not a Cloudinary URL (e.g. local dev with MEDIA_ROOT).
    """
    if not url:
        return ''

    # Non-Cloudinary URL (local dev): return as-is — no transformation possible
    if 'res.cloudinary.com' not in url:
        return url

    # Already has transformations injected — don't double-inject
    if '/upload/f_' in url or '/upload/q_' in url or '/upload/w_' in url:
        return url

    params = PRESETS.get(preset, PRESETS['thumbnail'])
    # Insert params right after /upload/
    optimised = _UPLOAD_RE.sub(rf'\g<1>{params}/', url, count=1)
    return optimised
