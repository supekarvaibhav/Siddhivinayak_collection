# Siddhivinayak Collection — Scaling Guide

This document is the single source of truth for everything that was simplified for the initial deployment and exactly what to do — file by file, line by line — when the store grows and needs those features back.

---

## Current State (Deployment-Ready)

The store currently runs on **2 services only**:

| Service | Role | Cost |
|---|---|---|
| `web` | Django + Gunicorn | ~\$2–3/mo on Railway |
| `redis` | Cache + sessions | \$0 via Upstash free OR skip with `USE_LOCAL_CACHE=True` |

All heavy lifting (Database, Media, Email) is handled by **external cloud services** already configured:

| What | Service | Cost |
|---|---|---|
| Database | Neon.tech (PostgreSQL) | Free tier |
| Media storage | Cloudinary | Free tier (25 GB) |
| Email | Brevo SMTP | Free tier (300/day) |
| Error tracking | Sentry | Free tier |

**Total infrastructure cost: \$2–5/month.**

---

## What Was Removed & Why

### Celery (Async Task Queue)

**What it did**: Ran two background tasks after each paid order:
1. Send confirmation email to customer
2. Push the order to Shiprocket

**Why removed**: Both tasks take only 1–3 seconds total. For a new store processing under 50 orders/day, making the customer wait 3 extra seconds on the confirmation redirect is completely acceptable. Running a Celery worker costs an extra \$2–3/month on Railway with zero benefit at this scale.

**Current behaviour**: Both tasks run synchronously (in-line) during the payment callback. If either fails, the error is logged to Sentry — the order is still marked as paid and the customer sees the confirmation page normally.

---

### Nginx (Reverse Proxy)

**What it did**: Sat in front of Gunicorn, served static files directly, handled SSL termination.

**Why removed**: Railway, Render, and Heroku all handle this at the platform level (their own proxy layer). Nginx is only needed when you self-host on a raw VPS/server where nothing sits in front of Django.

**Current behaviour**: WhiteNoise serves static files from within Django/Gunicorn. Railway's proxy handles SSL. This is correct and production-safe.

---

### Local PostgreSQL (docker-compose `db` service)

**What it did**: Ran a local Postgres container for development.

**Why removed**: The project uses **Neon.tech** cloud PostgreSQL — there is no local DB needed. All developers and all environments connect to the same cloud DB.

---

## Scaling Playbook

### Stage 1 → Stage 2: Add Redis (500–2,000 visitors/day)

**Trigger**: Homepage starts feeling slow, or Neon free-tier connection limits are hit.

**Action**: Switch from local memory cache to real Redis.

1. Sign up at [upstash.com](https://upstash.com) — free tier gives 10,000 requests/day.
2. Copy your Redis connection URL (it starts with `rediss://`).
3. Update your `.env`:

```env
USE_LOCAL_CACHE=False
REDIS_URL=rediss://default:YOUR_PASSWORD@YOUR_HOST.upstash.io:6379
```

4. Redeploy. No code changes needed — the settings already handle this via the `USE_LOCAL_CACHE` flag.

---

### Stage 2 → Stage 3: Add Celery (2,000–5,000 visitors/day)

**Trigger**: Customers complain about a 3–5 second delay on the order confirmation redirect, OR Shiprocket's API starts timing out and causing checkout failures.

**Step 1 — Add `celery` to `requirements.txt`**

Add this line at the bottom of the Cache & Sessions section:

```
celery>=5.4.0
```

**Step 2 — Re-enable Celery config in `app/siddhivinayak/settings.py`**

Add this block back (after the Admin site branding section):

```python
# ──────────────────────────────────────────────
# Celery Config
# ──────────────────────────────────────────────
CELERY_BROKER_URL = config('REDIS_URL', default='redis://127.0.0.1:6379/0')
CELERY_RESULT_BACKEND = config('REDIS_URL', default='redis://127.0.0.1:6379/0')
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_TIMEZONE = TIME_ZONE
```

**Step 3 — Switch `app/payments/views.py` to async Shiprocket push**

Find the `payment_callback` view. Replace:

```python
from delivery.utils import create_shiprocket_order
try:
    sr_order_id, sr_shipment_id = create_shiprocket_order(order)
    if sr_order_id:
        order.shiprocket_order_id = str(sr_order_id)
        order.shiprocket_shipment_id = str(sr_shipment_id)
        order.save(update_fields=['shiprocket_order_id', 'shiprocket_shipment_id'])
except Exception as e:
    logger.warning(f'Shiprocket push failed for order {order.order_number}: {e}')
```

With:

```python
from orders.tasks import push_order_to_shiprocket
push_order_to_shiprocket.delay(order.id)
```

**Step 4 — Switch `app/payments/services.py` to async email**

In `finalize_payment()`, replace the entire `try/except` email block:

```python
try:
    from django.core.mail import EmailMultiAlternatives
    from django.template.loader import render_to_string
    from django.conf import settings
    if order.user and order.user.email:
        subject = f"Order Confirmation - #{order.order_number}"
        text_content = (
            f"Hi {order.full_name},\n\n"
            f"Thank you for your order #{order.order_number} at Siddhivinayak Collection.\n"
            f"Your total is ₹{order.final_amount}.\n\n"
            f"We will notify you once it ships."
        )
        html_content = render_to_string('emails/order_confirmation.html', {'order': order})
        msg = EmailMultiAlternatives(
            subject=subject,
            body=text_content,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[order.user.email]
        )
        msg.attach_alternative(html_content, "text/html")
        msg.send()
        logger.info(f"Order confirmation email sent for {order.order_number}")
except Exception as e:
    logger.error(f"Failed to send confirmation email for {order.order_number}: {e}")
```

With:

```python
from orders.tasks import send_order_confirmation_email
send_order_confirmation_email.delay(order.id)
```

**Step 5 — Add the `celery_worker` service to `docker-compose.yml`**

Add this service block alongside `web` and `redis`:

```yaml
celery_worker:
  build: .
  command: celery -A siddhivinayak worker -l info --concurrency=2
  working_dir: /app/app
  env_file:
    - .env
  environment:
    - REDIS_URL=redis://redis:6379/0
  depends_on:
    - redis
    - web
  restart: unless-stopped
```

Also add the volume entry if not present:

```yaml
volumes:
  redis_data:
  static_volume:
```

**Step 6 — On Railway**: Add a second service pointing to the same repo, with start command:

```
celery -A siddhivinayak worker -l info --concurrency=2
```

Set working directory to `/app/app`.

---

### Stage 3 → Stage 4: Move to VPS (5,000+ visitors/day)

**Trigger**: Railway CPU/RAM limits being hit, need better India latency, or want full control.

**DigitalOcean Bangalore Droplet** — recommended entry point.

**Step 1 — Add Nginx back**

Add the `nginx` service to `docker-compose.yml`:

```yaml
nginx:
  build:
    context: ./nginx
    dockerfile: Dockerfile
  ports:
    - "80:80"
    - "443:443"
  volumes:
    - static_volume:/app/app/staticfiles
  depends_on:
    - web
  restart: unless-stopped
```

The `nginx/` directory and config already exist in the project — nothing else to change.

**Step 2 — SSL on VPS**

Install Certbot on the droplet and run:

```bash
certbot --nginx -d yourdomain.com -d www.yourdomain.com
```

Certbot auto-edits `nginx/default.conf` and adds HTTPS.

**Step 3 — Update `.env` on VPS**

```env
SECURE_SSL_REDIRECT=True    # VPS handles its own SSL, not a proxy
```

**Step 4 — Increase Gunicorn workers**

In `docker-compose.yml` web service command, change:

```
--workers 2
```

To:

```
--workers 4
```

Rule of thumb: `(2 × CPU cores) + 1`. A \$12/mo DO droplet has 2 vCPUs → use 5 workers.

---

### Stage 4 → Stage 5: AWS Mumbai (10,000+ visitors/day)

**Trigger**: Single VPS can't handle traffic spikes, need high availability, zero-downtime deploys.

**Services to set up on AWS `ap-south-1` (Mumbai)**:

| AWS Service | Purpose | Estimated Cost |
|---|---|---|
| EC2 t3.medium | Web + Celery | ~\$30/mo |
| RDS PostgreSQL t3.micro | Database (replace Neon) | ~\$15/mo |
| ElastiCache Redis t3.micro | Redis (replace Upstash) | ~\$15/mo |
| Application Load Balancer | Replaces Nginx | ~\$18/mo |
| CloudFront | CDN for static + Cloudinary | ~\$5/mo |
| **Total** | | **~\$83/mo** |

Additional things to set up at this stage:

- **GitHub Actions CI/CD** — auto-deploy on push to `main`
- **Celery Beat** — for scheduled tasks (daily sales reports, coupon expiry)
- **pytest-django test suite** — you need tests before AWS-scale deploys
- **AWS SES** — replace Brevo with SES (cheaper at high volume: \$0.10/1,000 emails)

---

## Feature Backlog (Not Yet Built)

These features are not yet in the codebase. Build them in this order when time allows:

### Priority 1 — Security (Before going live)

**Fix: Razorpay webhook signature verification**

File: `app/payments/views.py`, function `payment_webhook()`

Currently the webhook accepts any POST request without verifying it's from Razorpay. Add this check at the top of the function:

```python
import razorpay

@csrf_exempt
@require_POST
def payment_webhook(request):
    webhook_secret = config('RAZORPAY_WEBHOOK_SECRET', default='')
    if webhook_secret:
        signature = request.headers.get('X-Razorpay-Signature', '')
        try:
            client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))
            client.utility.verify_webhook_signature(
                request.body.decode('utf-8'),
                signature,
                webhook_secret
            )
        except razorpay.errors.SignatureVerificationError:
            logger.warning('Razorpay webhook signature verification failed.')
            return JsonResponse({'status': 'invalid signature'}, status=400)
    # ... rest of the function
```

Also add to `.env`:
```env
RAZORPAY_WEBHOOK_SECRET=your_webhook_secret_from_razorpay_dashboard
```

And to `settings.py`:
```python
RAZORPAY_WEBHOOK_SECRET = config('RAZORPAY_WEBHOOK_SECRET', default='')
```

---

**Fix: Re-validate stock at checkout**

File: `app/orders/views.py`, function `checkout()`, inside the `if request.method == 'POST':` block.

Add this check **before** `Order.objects.create(...)`:

```python
# Re-validate stock before creating the order
for item in cart:
    if item['variant'].stock < item['quantity']:
        messages.error(
            request,
            f"Sorry, \"{item['product'].name}\" ({item['variant'].size} / {item['variant'].color}) "
            f"is no longer available in the quantity you selected. Please update your cart."
        )
        return redirect('cart:detail')
```

---

### Priority 2 — SEO (First week after launch)

**Add `sitemap.xml`**

1. Add `django.contrib.sitemaps` to `INSTALLED_APPS` in `settings.py`.
2. Create `app/catalog/sitemaps.py`:

```python
from django.contrib.sitemaps import Sitemap
from .models import Product, Category

class ProductSitemap(Sitemap):
    changefreq = 'weekly'
    priority = 0.8

    def items(self):
        return Product.objects.filter(is_active=True)

    def lastmod(self, obj):
        return obj.updated_at

class CategorySitemap(Sitemap):
    changefreq = 'monthly'
    priority = 0.6

    def items(self):
        return Category.objects.filter(is_active=True)
```

3. Register in `app/siddhivinayak/urls.py`:

```python
from django.contrib.sitemaps.views import sitemap
from catalog.sitemaps import ProductSitemap, CategorySitemap

sitemaps = {
    'products': ProductSitemap,
    'categories': CategorySitemap,
}

urlpatterns = [
    path('sitemap.xml', sitemap, {'sitemaps': sitemaps}, name='django.contrib.sitemaps.views.sitemap'),
    # ... existing patterns
]
```

**Add `robots.txt`**

Create `app/templates/robots.txt`:

```
User-agent: *
Allow: /
Disallow: /admin/
Disallow: /cart/
Disallow: /orders/
Disallow: /accounts/
Sitemap: https://yourdomain.com/sitemap.xml
```

Add a view in `app/pages/views.py`:

```python
from django.http import HttpResponse
from django.template.loader import render_to_string

def robots_txt(request):
    content = render_to_string('robots.txt')
    return HttpResponse(content, content_type='text/plain')
```

Register in `app/pages/urls.py`:

```python
path('robots.txt', views.robots_txt, name='robots_txt'),
```

---

### Priority 3 — Business Features (First month)

**Cash on Delivery (COD)**

COD is critical for Indian e-commerce. Needs:
- A new payment method option on checkout
- New `Order.PaymentMethod` field (`PREPAID` / `COD`)
- Skip Razorpay for COD orders — go straight to order confirmation
- Admin can mark COD orders as paid on delivery

**Order pagination** in `app/orders/views.py`:

```python
from django.core.paginator import Paginator

def order_history(request):
    all_orders = Order.objects.filter(user=request.user).order_by('-created_at')
    paginator = Paginator(all_orders, 10)
    page = request.GET.get('page')
    orders = paginator.get_page(page)
    return render(request, 'orders/history.html', {'orders': orders})
```

**Product Reviews & Ratings**

New app `reviews/` with a `Review` model (user, product, rating 1–5, comment, created_at).

---

### Priority 4 — Infrastructure (Before Stage 3)

**Automated Tests**

Install: `pip install pytest-django pytest-cov`

Create `pytest.ini` in root:

```ini
[pytest]
DJANGO_SETTINGS_MODULE = siddhivinayak.settings
python_files = tests.py test_*.py *_tests.py
```

Minimum tests to write:
- Cart: add, remove, total price calculation
- Coupon: validation, discount calculation
- Payment: mock Razorpay callback, verify stock deduction, verify order status

**GitHub Actions CI**

Create `.github/workflows/ci.yml`:

```yaml
name: CI

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    services:
      postgres:
        image: postgres:15
        env:
          POSTGRES_DB: test_db
          POSTGRES_USER: postgres
          POSTGRES_PASSWORD: postgres
        options: >-
          --health-cmd pg_isready
          --health-interval 10s
          --health-timeout 5s
          --health-retries 5

    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - run: pip install -r requirements.txt pytest-django
      - run: pytest app/
        env:
          DATABASE_URL: postgres://postgres:postgres@localhost:5432/test_db
          SECRET_KEY: ci-test-secret-key
          USE_LOCAL_CACHE: "True"
          DEBUG: "True"
```

---

## Cost Progression Reference

| Stage | Daily Visitors | Monthly Orders | Hosting | Total/Month |
|---|---|---|---|---|
| Launch | 0–500 | 0–50 | Railway \$5 | ~\$5 |
| Growing | 500–2,000 | 50–200 | Railway \$5 + Upstash \$0 | ~\$5 |
| Scaling | 2,000–5,000 | 200–500 | DO Bangalore \$12 | ~\$12 |
| Established | 5,000–15,000 | 500–1,500 | DO \$24 + Celery | ~\$24 |
| Large | 15,000+ | 1,500+ | AWS Mumbai | ~\$80–100 |

---

## Better Services & Technology Recommendations

Honest, opinionated upgrades — ranked by impact. Each recommendation explains why it is better than the current solution, what it costs, and how hard it is to adopt.

---

### 1. Cloudflare Free CDN + DDoS Protection

**Current**: No CDN. Every visitor request hits your Railway server directly from anywhere in India.

**Better**: [Cloudflare](https://cloudflare.com) free tier — genuinely one of the best free services in tech.

**What you get for \$0/month**:
- CDN with PoPs in Mumbai, Chennai, Delhi — pages load faster for Indian users
- DDoS protection — handles attacks that would take down your server instantly
- Automatic SSL certificate
- Bot protection and firewall rules
- Auto-minification of HTML/CSS/JS
- Analytics dashboard (requests, threats, bandwidth)

**Setup — 10 minutes**:
1. Add your domain at cloudflare.com
2. Change nameservers to Cloudflare's (your domain registrar dashboard)
3. Enable orange-cloud "Proxied" for your A record
4. In Cloudflare → SSL/TLS → set to **"Full"** mode (not Flexible, since Railway already has SSL)

> This is the single highest-impact zero-cost improvement possible after launch.

---

### 2. Replace Brevo with Resend.com (Transactional Email)

**Current**: Brevo SMTP — free 300 emails/day.

**Better**: [Resend.com](https://resend.com)

| | Brevo | Resend |
|---|---|---|
| Free tier | 300/day | 3,000/month |
| Deliverability | Good | Excellent |
| Developer experience | Legacy SMTP config | Modern REST API |
| Pricing (20K emails) | \$25/mo | \$20/mo for 50K |

**How to switch** — 4 lines in `settings.py`:

```python
# pip install django-resend  →  add to requirements.txt
EMAIL_BACKEND = 'django_resend.backends.ResendEmailBackend'
RESEND_API_KEY = config('RESEND_API_KEY', default='')
DEFAULT_FROM_EMAIL = 'Siddhivinayak Collection <orders@yourdomain.com>'
```

Add to `.env`:
```env
RESEND_API_KEY=re_xxxxx
```

> Resend requires a verified domain, which also improves Razorpay receipt email deliverability significantly.

---

### 3. Replace Neon with Supabase (Database)

**Current**: Neon.tech — good free PostgreSQL, but free tier has connection limits.

**Better**: [Supabase](https://supabase.com)

| | Neon | Supabase |
|---|---|---|
| Free storage | 0.5 GB | 500 MB |
| Connection pooling | Manual (PgBouncer extra) | Built-in (free) |
| Dashboard | Good | Excellent — table editor, SQL editor |
| Backups | 7-day | 7-day |
| Extras | DB only | Storage, Auth, Realtime (unused but available) |

**How to switch**: Copy connection string from Supabase → replace `DATABASE_URL` in `.env`. Zero code changes needed — both are PostgreSQL.

---

### 4. Add UptimeRobot (Free Uptime Monitoring)

**Current**: No monitoring. If the store goes down at 3am you find out when a customer complains.

**Better**: [UptimeRobot](https://uptimerobot.com) — free, checks every 5 minutes, alerts via email/WhatsApp/Telegram.

**Setup — 5 minutes**:
1. Create free account
2. Add monitor: HTTP, URL `https://yourdomain.com/en/`
3. Add your phone number for WhatsApp alerts

Free tier: 50 monitors, 5-minute intervals. More than enough forever.

---

### 5. Add WhatsApp / SMS Notifications (India-Critical)

**Current**: Only email. Most Indian customers ignore emails but read WhatsApp in seconds.

**Option A — MSG91** (Indian company, best for transactional SMS + WhatsApp)

Used by Zomato, Swiggy, Zepto. ₹0.15–0.25/SMS.

```python
# In payments/services.py, after finalize_payment():
import requests

def send_order_sms(phone, order):
    url = "https://api.msg91.com/api/v5/flow/"
    payload = {
        "template_id": config('MSG91_ORDER_TEMPLATE_ID'),
        "recipients": [{
            "mobiles": f"91{phone}",
            "order_number": order.order_number,
            "amount": str(order.final_amount),
        }]
    }
    headers = {"authkey": config('MSG91_API_KEY'), "content-type": "application/json"}
    try:
        requests.post(url, json=payload, headers=headers, timeout=5)
    except Exception:
        pass  # Non-critical
```

Add to `.env`:
```env
MSG91_API_KEY=your_key
MSG91_ORDER_TEMPLATE_ID=your_template_id
```

**Option B — Interakt / Wati** (WhatsApp Business API)

WhatsApp order update: *"Your order SC-20260920-A1B2 is confirmed! Total ₹1,499. We'll notify you when it ships."*

Both have free trials. Interakt starts at ₹999/mo. Worth it — WhatsApp open rates are 80–90% vs email's 20%.

---

### 6. Add Cash on Delivery (COD) — India Priority

**Current**: Only Razorpay prepaid. ~40% of Indian online shoppers refuse to pay online.

**How to add COD** — 3 file changes:

**`orders/models.py`** — add payment method field to Order:
```python
class PaymentMethod(models.TextChoices):
    PREPAID = 'prepaid', _('Prepaid (Online)')
    COD = 'cod', _('Cash on Delivery')

payment_method = models.CharField(
    _('payment method'), max_length=10,
    choices=PaymentMethod.choices, default=PaymentMethod.PREPAID
)
```

**`orders/views.py`** — in `checkout()` POST, check payment method:
```python
payment_method = request.POST.get('payment_method', 'prepaid')
order = Order.objects.create(..., payment_method=payment_method)

if payment_method == 'cod':
    order.status = Order.Status.CONFIRMED
    order.save(update_fields=['status'])
    # Send confirmation email
    # Push to Shiprocket with payment_method='COD'
    return redirect('orders:confirmation', order_id=order.id)
else:
    return redirect('payments:initiate', order_id=order.id)
```

**`delivery/utils.py`** — in `create_shiprocket_order()`, use dynamic payment method:
```python
'payment_method': 'COD' if order.payment_method == 'cod' else 'Prepaid',
```

Then update the checkout template to show a COD radio button option.

---

### 7. Add django-axes (Brute Force Protection)

**Current**: No protection against automated login attacks.

**Better**: [django-axes](https://django-axes.readthedocs.io) — locks accounts after N failed attempts.

Add to `requirements.txt`: `django-axes>=6.0`

In `settings.py`:
```python
INSTALLED_APPS += ['axes']
MIDDLEWARE += ['axes.middleware.AxesMiddleware']  # must be last
AUTHENTICATION_BACKENDS = [
    'axes.backends.AxesStandaloneBackend',
    'django.contrib.auth.backends.ModelBackend',
]
AXES_FAILURE_LIMIT = 5        # Lock after 5 failed attempts
AXES_COOLOFF_TIME = 1         # Unlock after 1 hour
AXES_LOCKOUT_PARAMETERS = ['ip_address', 'username']
```

Run `python manage.py migrate`. Done — 10-minute security upgrade.

---

### 8. Add django-ratelimit (Endpoint Rate Limiting)

**Current**: No rate limiting — anyone can spam your coupon or checkout endpoint.

Add to `requirements.txt`: `django-ratelimit>=4.0`

In `orders/views.py`:
```python
from django_ratelimit.decorators import ratelimit

@login_required
@ratelimit(key='user', rate='10/m', block=True)
def checkout(request):
    ...

@login_required
@ratelimit(key='user', rate='5/m', block=True)
def apply_coupon(request):
    ...
```

In `payments/views.py`:
```python
@login_required
@ratelimit(key='user', rate='5/m', block=True)
def initiate_payment(request, order_id):
    ...
```

---

### 9. Add Alpine.js (Frontend Interactivity)

**Current**: HTMX for server interactions + vanilla JS in `main.js`. Works, but complex UI logic is messy in vanilla JS.

**Better companion**: [Alpine.js](https://alpinejs.dev) — 15KB, no build step, pairs perfectly with HTMX and Django templates.

Add to `templates/base.html` just before `</head>`:
```html
<script defer src="https://cdn.jsdelivr.net/npm/alpinejs@3.x.x/dist/cdn.min.js"></script>
```

**Use case — Product image gallery** (in `catalog/product_detail.html`):
```html
<div x-data="{ active: '{{ product.primary_image.image.url }}' }">
    <img :src="active" class="w-full rounded-lg main-image">
    <div class="flex gap-2 mt-2">
        {% for img in product.images.all %}
        <img src="{{ img.image.url }}"
             @click="active = '{{ img.image.url }}'"
             class="w-20 h-20 object-cover rounded cursor-pointer border-2"
             :class="active === '{{ img.image.url }}' ? 'border-primary' : 'border-transparent'">
        {% endfor %}
    </div>
</div>
```

Zero JavaScript files. Zero build tools. Instant image switching without a server round-trip.

---

### 10. Add Typesense (Smart Product Search)

**Current**: `icontains` SQL search — no typo tolerance, no relevance ranking, slow on large catalogs.

**Better**: [Typesense](https://typesense.org) — open source, <5ms search, typo-tolerant.

| Feature | Current SQL | Typesense |
|---|---|---|
| Typo tolerance | ❌ | ✅ "kurtta" → finds "kurta" |
| Speed | ~100ms | ~5ms |
| Relevance ranking | ❌ | ✅ |
| Faceted filtering | ❌ | ✅ (size, color, price) |
| Hosting | Free (built-in) | Free tier (100K searches/mo) |

Add to `requirements.txt`: `typesense>=0.15.1`

Create `app/catalog/search.py`:
```python
import typesense
from django.conf import settings

client = typesense.Client({
    'api_key': settings.TYPESENSE_API_KEY,
    'nodes': [{'host': settings.TYPESENSE_HOST, 'port': '443', 'protocol': 'https'}],
    'connection_timeout_seconds': 5
})

PRODUCTS_SCHEMA = {
    'name': 'products',
    'fields': [
        {'name': 'id', 'type': 'string'},
        {'name': 'name', 'type': 'string'},
        {'name': 'description', 'type': 'string'},
        {'name': 'category', 'type': 'string'},
        {'name': 'price', 'type': 'float'},
        {'name': 'in_stock', 'type': 'bool'},
    ]
}

def index_product(product):
    client.collections['products'].documents.upsert({
        'id': str(product.id),
        'name': product.name,
        'description': product.description,
        'category': str(product.category),
        'price': float(product.effective_price),
        'in_stock': product.in_stock,
    })

def search_products(query):
    return client.collections['products'].documents.search({
        'q': query,
        'query_by': 'name,description',
        'num_typos': 2,
        'sort_by': '_text_match:desc',
    })
```

In `catalog/views.py`, replace the SQL `Q()` search with `search_products(query)`.

Add to `.env`:
```env
TYPESENSE_API_KEY=your_api_key
TYPESENSE_HOST=your_cluster.typesense.net
```

---

### 11. Add PostHog (Product Analytics + Session Recording)

**Current**: No analytics. You have no visibility into which products users browse, where they drop off in checkout, or why they do not convert.

**Better**: [PostHog](https://posthog.com) — open source, privacy-friendly, free 1M events/month.

What you get:
- Full user journey tracking
- Funnel analysis (homepage → product → cart → checkout → paid) — find exactly where customers drop off
- Session recordings — watch what real users do on your site
- Heatmaps
- A/B testing with feature flags

**Setup — paste one snippet in `templates/base.html`**:
```html
<script>
    !function(t,e){...}(document,window.posthog||[]);
    posthog.init('YOUR_PROJECT_API_KEY', {api_host:'https://app.posthog.com'})
</script>
```

Get the full snippet after creating a free account at posthog.com. That is the entire setup.

---

### 12. Add django-simple-history (Admin Audit Trail)

**Current**: No record of who changed what. If a product price is changed or a product is deleted, there is no trace.

Add to `requirements.txt`: `django-simple-history>=3.4`

In `settings.py`:
```python
INSTALLED_APPS += ['simple_history']
MIDDLEWARE += ['simple_history.middleware.HistoryRequestMiddleware']
```

In `catalog/models.py`:
```python
from simple_history.models import HistoricalRecords

class Product(models.Model):
    ...
    history = HistoricalRecords()

class ProductVariant(models.Model):
    ...
    history = HistoricalRecords()
```

Run `python manage.py migrate`. Now every price change and stock edit shows up in admin with timestamp and user. Essential once you have multiple admins.

---

### 13. Add django-cachalot (Automatic Query Caching)

**Current**: Only homepage queries are manually cached. Every other page hits the database on every request.

**Better**: [django-cachalot](https://django-cachalot.readthedocs.io) — automatically caches all ORM queries in Redis and invalidates cache when data changes. Zero manual effort.

Add to `requirements.txt`: `django-cachalot>=2.6`

In `settings.py` (only enable when Redis is configured):
```python
if not config('USE_LOCAL_CACHE', default=False, cast=bool):
    INSTALLED_APPS += ['cachalot']
```

That is the entire setup. Category pages, product listings, and search all become automatically cached. Typical performance improvement: 50–80% faster on repeat requests.

> Requires Redis (Upstash free tier). Only enable when `USE_LOCAL_CACHE=False`.

---

### 14. Add Pre-commit Hooks (Code Quality)

**Current**: No automated code style enforcement.

Create `.pre-commit-config.yaml` in project root:
```yaml
repos:
  - repo: https://github.com/psf/black
    rev: 24.3.0
    hooks:
      - id: black
        args: [--line-length=100]

  - repo: https://github.com/pycqa/isort
    rev: 5.13.2
    hooks:
      - id: isort
        args: [--profile=black]

  - repo: https://github.com/pycqa/flake8
    rev: 7.0.0
    hooks:
      - id: flake8
        args: [--max-line-length=100, --exclude=migrations]

  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v4.5.0
    hooks:
      - id: trailing-whitespace
      - id: end-of-file-fixer
      - id: check-merge-conflict
      - id: debug-statements
```

Install and activate:
```bash
pip install pre-commit
pre-commit install
```

Every `git commit` now auto-formats code and blocks bad commits. Zero ongoing maintenance.

---

### 15. Add Social Login via django-allauth

**Current**: Only email + password signup. Many users abandon registration forms.

**Better**: [django-allauth](https://django-allauth.readthedocs.io) — Google, Facebook, Instagram login in a few hours.

For an Indian clothing store, Google login has the highest adoption. Setup:

Add to `requirements.txt`: `django-allauth>=0.61.0`

In `settings.py`:
```python
INSTALLED_APPS += [
    'allauth',
    'allauth.account',
    'allauth.socialaccount',
    'allauth.socialaccount.providers.google',
]

AUTHENTICATION_BACKENDS = [
    'django.contrib.auth.backends.ModelBackend',
    'allauth.account.auth_backends.AuthenticationBackend',
]

SOCIALACCOUNT_PROVIDERS = {
    'google': {
        'SCOPE': ['profile', 'email'],
        'AUTH_PARAMS': {'access_type': 'online'},
    }
}
```

Get Google OAuth credentials from [Google Cloud Console](https://console.cloud.google.com) → OAuth 2.0 Client IDs → add your domain. Free.

---

### Summary: Upgrade Priority Table

| # | Upgrade | Cost | Effort | Impact |
|---|---|---|---|---|
| 1 | Cloudflare CDN + DDoS | \$0 | 10 min | 🔥 Very High |
| 2 | UptimeRobot monitoring | \$0 | 5 min | 🔥 Very High |
| 3 | Razorpay webhook security fix | \$0 | 15 min | 🔥 High (security) |
| 4 | Stock re-check at checkout | \$0 | 20 min | 🔥 High (business) |
| 5 | COD payment option | \$0 | 3 hrs | 🔥 Very High (India) |
| 6 | WhatsApp/SMS via MSG91 | ₹0.15/SMS | 2 hrs | 🔥 Very High (India) |
| 7 | PostHog analytics | \$0 | 10 min | ⚡ High |
| 8 | django-axes brute force | \$0 | 15 min | 🔥 High (security) |
| 9 | django-ratelimit | \$0 | 30 min | ⚡ Medium (security) |
| 10 | Alpine.js for image gallery | \$0 | 2 hrs | ⚡ Medium (UX) |
| 11 | Resend.com email | \$0 | 30 min | ⚡ Medium |
| 12 | Pre-commit hooks | \$0 | 20 min | ⚡ Medium (dev) |
| 13 | django-simple-history audit | \$0 | 30 min | ⚡ Medium |
| 14 | Google social login | \$0 | 2 hrs | ⚡ Medium |
| 15 | django-cachalot query cache | \$0 | 10 min | ⚡ Medium (perf, needs Redis) |
| 16 | Supabase (replace Neon) | \$0 | 5 min | ⚡ Low-Medium |
| 17 | Typesense smart search | \$0 | 3 hrs | ⚡ Medium |
| 18 | django-silk dev profiling | \$0 | 30 min | ⚡ Dev only |
| 19 | Plausible analytics | \$9/mo | 5 min | ⚡ Medium |
| 20 | BunnyCDN media (replace Cloudinary) | ~\$1/mo | 2 hrs | Low (at scale only) |
| 21 | AWS Mumbai full migration | ~\$80/mo | 2 days | At scale only |
