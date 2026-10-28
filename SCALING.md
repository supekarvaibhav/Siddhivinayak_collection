# Siddhivinayak Collection — Scaling & Performance Playbook 📈

This document serves as the master engineering roadmap for scaling the **Siddhivinayak Collection** e-commerce platform from launch through 15,000+ daily visitors. It records architectural trade-offs, completed upgrades, and step-by-step implementation playbooks for future infrastructure milestones.

---

## 1. Current State (Production Deployment)

The platform operates on a dedicated VPS with Cloudflare edge caching, minimizing latency across India while maintaining low overhead:

| Component | Technology | Tier / Cost |
|---|---|---|
| **App Server** | Django 5.1 + Gunicorn (2 sync workers) + Docker Compose | \$6/mo on DigitalOcean (Bangalore `BLR1`, 1GB RAM + 2GB Swap) |
| **Reverse Proxy & Edge** | Nginx on host + Cloudflare CDN (Full Strict SSL, Bot Fight Mode) | Free |
| **Database** | Serverless PostgreSQL ([Neon.tech](https://neon.tech)) | Free Tier (0.5 GB, PgBouncer pooling) |
| **Cache & Sessions** | [Upstash Redis](https://upstash.com) (Serverless TLS) | Free Tier (10k commands/day) or `USE_LOCAL_CACHE=True` |
| **Media & CDN** | [Cloudinary](https://cloudinary.com) (Auto-WebP, CDN) | Free Tier (25 GB storage & bandwidth) |
| **Transactional Email** | [Brevo](https://www.brevo.com) REST API via `django-anymail` (HTTPS Port 443) | Free Tier (300 emails/day) |
| **Logistics** | Shiprocket API with dynamic parcel sizing | Pay-as-you-go per shipment |
| **Error Tracking** | [Sentry](https://sentry.io) | Free Tier (5,000 errors/month) |

**Total baseline infrastructure cost: ~\$6/month (~₹540/month).**

---

## 2. Completed Architectural Enhancements ✅

The following high-impact security, performance, and conversion features have already been engineered into the codebase:

1. **Concurrency-Safe Inventory Row Locking (`select_for_update`):**
   * Prevents flash-sale overselling by acquiring database row locks within `transaction.atomic()` during checkout.
2. **Cryptographic Razorpay Webhook & Signature Verification:**
   * Validates Razorpay SHA256 signatures with 3-tier fallback order resolution in callbacks.
3. **Hybrid Persistent Shopping Cart:**
   * Persistent database storage (`CartItem`) for logged-in customers across devices, session cart for guests, and automatic signal-based cart merge (`merge_session_cart_on_login`) upon authentication.
4. **Live Database Price Security:**
   * Real-time querying of `variant.effective_price` during cart iteration and total calculation, eliminating stale session pricing exploits.
5. **Non-Blocking Post-Purchase Processing:**
   * Shiprocket shipment creation and Brevo transactional email sending are offloaded to Python daemon threads (`threading.Thread(daemon=True)`), ensuring immediate customer checkout redirection.
6. **Brevo REST API over HTTPS (`django-anymail`):**
   * Replaced blocking SMTP (which times out on cloud PaaS platforms like Railway due to outbound port 587/465 blocks) with HTTPS REST API calls over port 443.
7. **Dynamic Package Weight & Dimensional Calculation:**
   * `ProductVariant` records `weight_kg`, `length_cm`, `breadth_cm`, and `height_cm` to dynamically size courier shipments and eliminate carrier billing disputes.
8. **Automated SEO & Social Graph:**
   * Dynamic `/sitemap.xml`, `/robots.txt`, Open Graph social preview tags, and Schema.org JSON-LD structured data for Google Shopping.
9. **Endpoint Rate Limiting (`django-ratelimit`):**
   * Protected login (`10/min`), signup (`5/hr`), and coupon validation (`20/hr`) against brute-force attacks backed by Redis, with a custom `429.html` error template.
10. **Real-time Festive Flash Sales Engine:**
    * Scheduled discount events with animated client-side countdown timers and catalog badges.
11. **Alpine.js & Pre-compiled Tailwind CSS:**
    * Compile-time Tailwind CSS + DaisyUI bundle with WhiteNoise gzip compression (~20 KB), accompanied by lightweight Alpine.js for client UI state.
12. **Google Social Authentication (`django-allauth`):**
    * One-tap social login reducing registration friction.
13. **Admin 1-Click Email Resend & Delivery Diagnostics:**
    * Instant manual email triggers and dispatch logging in Django Admin.

---

## 3. Scaling Playbook: Stage by Stage

```mermaid
flowchart LR
    Stage1["Stage 1 & 2: Active ✅<br>(0-2K/day)<br>DO Bangalore + Cloudflare CDN"] --> Stage3["Stage 3: Scale<br>(2K-5K/day)<br>Celery Worker"]
    Stage3 --> Stage4["Stage 4: Established<br>(5K-15K/day)<br>Resize Droplet (2GB/4GB) + On-Host Postgres"]
    Stage4 --> Stage5["Stage 5: Enterprise<br>(15K+/day)<br>AWS Mumbai Multi-AZ"]
```

### Stage 1 & 2: DigitalOcean Bangalore + Cloudflare CDN (COMPLETED ✅)
* **Status:** Fully active in production.
* **Architecture:** DigitalOcean Bangalore Droplet ($6/mo, 1GB RAM + 2GB swap) with Nginx reverse proxy and Cloudflare CDN proxy (Full Strict SSL, edge caching). Latency across India is ~15–30ms.
* **Next optimization:** When ready, add Cloudflare Page Cache rules for static assets (`/static/*`) and auto-minification.

---

### Stage 2 → Stage 3: Transition to Dedicated Celery Worker (2,000–5,000 visitors/day)
* **Trigger:** Order volume exceeds 200 orders/day, or external logistics/email APIs experience transient timeouts requiring automated retries and dead-letter queues.
* **Architecture Shift:** Replace the current in-process daemon threads with a dedicated Celery worker backed by Redis.

#### Step 1 — Add Celery to `requirements.txt`
```text
celery>=5.4.0
```

#### Step 2 — Configure Celery in `app/siddhivinayak/settings.py`
```python
CELERY_BROKER_URL = config('REDIS_URL')
CELERY_RESULT_BACKEND = config('REDIS_URL')
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_TIMEZONE = TIME_ZONE
```

#### Step 3 — Define Background Tasks in `app/orders/tasks.py`
```python
from celery import shared_task
from delivery.utils import create_shiprocket_order
from orders.emails import send_order_confirmation_email

@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def push_order_to_shiprocket_task(self, order_id):
    from orders.models import Order
    order = Order.objects.get(id=order_id)
    try:
        create_shiprocket_order(order)
    except Exception as exc:
        raise self.retry(exc=exc)

@shared_task(bind=True, max_retries=3, default_retry_delay=30)
def send_order_confirmation_email_task(self, order_id):
    from orders.models import Order
    order = Order.objects.get(id=order_id)
    try:
        send_order_confirmation_email(order)
    except Exception as exc:
        raise self.retry(exc=exc)
```

#### Step 4 — Run Celery Worker on Railway
Create a second Railway service in the same project pointing to the repository:
```bash
celery -A siddhivinayak worker -l info --concurrency=2
```

---

### Stage 3 → Stage 4: Migrate to DigitalOcean VPS in Bangalore (5,000–15,000 visitors/day)
* **Trigger:** Railway usage costs climb above \$25/month or ultra-low domestic latency (<20ms across India) is required.
* **Target Spec:** DigitalOcean Droplet in `BLR1` (Bengaluru) — 2 vCPUs, 4 GB RAM, NVMe SSD (~\$24/mo).
* **Architecture:**
  * Run Docker Compose with Nginx reverse proxy handling SSL certificates via Certbot.
  * Increase Gunicorn workers: `workers = 5` (`(2 × cores) + 1`).
  * Run local or managed Redis.

---

### Stage 4 → Stage 5: Full AWS Mumbai Multi-AZ Architecture (15,000+ visitors/day)
* **Trigger:** National advertising campaigns, television promotions, or high-volume festive sale traffic spikes.
* **Target Architecture (AWS `ap-south-1` Mumbai):**
  * **Compute:** ECS Fargate containers (auto-scaling web & Celery workers).
  * **Database:** AWS RDS PostgreSQL (Multi-AZ with read replica).
  * **Cache:** AWS ElastiCache for Redis.
  * **Edge & CDN:** AWS CloudFront CDN in front of Application Load Balancer (ALB).
  * **Storage:** AWS S3 + CloudFront (or BunnyCDN).
  * **Email:** Amazon Simple Email Service (SES) at \$0.10 per 1,000 emails.

---

## 4. Priority Feature Backlog for Future Business Milestones

### 1. Cash on Delivery (COD) Payment Option
* **Business Need:** Up to 35–45% of tier-2 and tier-3 Indian apparel shoppers prefer paying on delivery.
* **Implementation Plan:**
  1. Add `payment_method = models.CharField(choices=[('prepaid', 'Online'), ('cod', 'Cash on Delivery')])` to `Order`.
  2. In `orders/views.py`, allow customers selecting COD to bypass Razorpay and transition directly to `Order.Status.CONFIRMED`.
  3. Pass `'payment_method': 'COD'` to Shiprocket so the courier collects cash at the doorstep.

### 2. WhatsApp Order Updates via MSG91 or Interakt
* **Business Need:** Indian open rates for WhatsApp messages reach 85–90% compared to 20% for email.
* **Implementation Plan:**
  * Trigger automated WhatsApp template messages upon order placement, shipping dispatch with AWB link, and out-for-delivery notifications.

### 3. Smart Typo-Tolerant Product Search (Typesense)
* **Business Need:** Instant instant-as-you-type search with misspelling tolerance (e.g., searching "kurtti" finds "kurta").
* **Implementation Plan:**
  * Deploy Typesense Cloud or self-hosted instance and sync `Product` records on save using Django signals.

### 4. Product Reviews, Ratings & Customer Photo Uploads
* **Business Need:** Social proof significantly boosts conversion rates on fashion apparel.
* **Implementation Plan:**
  * Create `reviews` app with verified buyer checks, 5-star rating aggregates, and moderation filters.

---

## 5. Cost vs. Traffic Progression Reference

| Growth Phase | Daily Visitors | Monthly Orders | Recommended Hosting Architecture | Total Monthly Infra Cost |
|---|---|---|---|---|
| **Phase 1: Launch** | 0–500 | 0–50 | Railway + Neon Free + Upstash Free + Brevo Free | ~\$2–5 |
| **Phase 2: Growth** | 500–2,000 | 50–200 | Railway + Cloudflare CDN + Upstash Redis | ~\$5–10 |
| **Phase 3: Scaling** | 2,000–5,000 | 200–500 | Railway Web + Celery Worker + Upstash Redis | ~\$15–20 |
| **Phase 4: Established** | 5,000–15,000 | 500–1,500 | DigitalOcean Bangalore VPS (Nginx + Gunicorn + Redis) | ~\$24–35 |
| **Phase 5: Enterprise** | 15,000+ | 1,500+ | AWS Mumbai (ECS Fargate + RDS Multi-AZ + CloudFront) | ~\$80–120 |
