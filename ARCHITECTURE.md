# Siddhivinayak Collection — Technical Architecture & System Design 🏗️

This document outlines the technical architecture, design patterns, data flows, and infrastructure specifications of the **Siddhivinayak Collection** e-commerce platform.

---

## 1. High-Level Tech Stack Overview

### 1.1 Backend Core
* **Framework:** Django 5.1 (Python 3.12)
* **Application Server:** Gunicorn with synchronous workers (2 workers, `gunicorn.conf.py`) behind Nginx reverse proxy.
* **Database:** Serverless Cloud PostgreSQL ([Neon.tech](https://neon.tech)) accessed via `psycopg2-binary` and `dj-database-url`.
* **Caching & Sessions:** [Upstash Redis](https://upstash.com) (Redis over TLS) configured via `django-redis` with automatic `LocMemCache` development fallback.
* **Static Assets:** [WhiteNoise](http://whitenoise.evans.io/) with strict hash manifests and gzip/brotli compression.

### 1.2 Frontend Architecture
* **Server-Side Rendering (SSR):** Django Templates with modular partials for fast initial load and zero JS hydration penalties.
* **Dynamic Interactivity:** [HTMX](https://htmx.org/) for server-driven AJAX updates (Add-to-Cart, Wishlist toggle, cart quantity manipulation) returning localized HTML snippets without full-page reloads.
* **Client UI State:** [Alpine.js](https://alpinejs.dev/) for client-side state manipulation (checkout mode switcher, alert dismissals, interactive image galleries, dropdown toggles).
* **CSS & Design System:** Tailwind CSS + DaisyUI pre-compiled at build time via Node.js 20 into a single minified bundle (`static/css/tailwind.output.css`, ~20 KB gzip). No client-side compilation overhead.
* **Iconography:** Bootstrap Icons (`bi bi-*`).
* **Internationalization:** `django-modeltranslation` providing localized database columns (`name_en`, `name_mr`, `description_en`, `description_mr`) with `/en/` and `/mr/` prefix routing.

### 1.3 Commerce & Cloud Services
* Razorpay processes prepaid UPI, card, NetBanking, and wallet payments. The browser callback checks capture with the Razorpay API. Signed webhooks can confirm payment independently.
* **Logistics & Fulfillment:** Shiprocket REST API with dynamic parcel dimensions and weight calculation from `ProductVariant`.
* **Transactional Email:** Brevo REST API via `django-anymail[brevo]` (over HTTPS port 443 — immune to cloud PaaS SMTP port blocks) with fallback to SMTP.
* **Media & CDN:** Cloudinary via `django-cloudinary-storage` with automatic WebP conversion and responsive asset delivery.
* **Error Monitoring:** Sentry SDK with Django integration and environment-level tagging.

---

## 2. Decoupled Django App Structure

The platform is designed around modular, decoupled domain applications:

```text
app/
├── accounts/    # User identity, address management, auth & wishlists
├── catalog/     # Products, hierarchical categories, variants, inventory & images
├── cart/        # Hybrid shopping cart (DB-backed for users, session for guests)
├── orders/      # Orders, order items, guest checkout & email templates
├── payments/    # Razorpay integration, callbacks, webhook verification
├── delivery/    # Shiprocket integration & shipment dispatch
├── offers/      # Coupons, promotional banners & festive flash sales
└── pages/       # Static content, policy pages & legal disclosures
```

### Detailed Responsibility & Data Models

| App | Primary Responsibilities | Key Models & Fields |
|---|---|---|
| `accounts` | Authentication, profile management, addresses, and wishlist. | `CustomUser`, `Address` (with 10-digit Indian phone regex and atomic `is_default` assignment), `Wishlist` |
| `catalog` | Product catalog, MPTT hierarchy, variant specifications, and packaging dimensions. | `Category` (MPTT hierarchy), `Product` (with `is_returnable`, `is_exchangeable`, sale start/end), `ProductVariant` (`weight_kg`, `length_cm`, `breadth_cm`, `height_cm`, stock, SKU, price override), `ProductImage` |
| `cart` | Cart business logic with database persistence for users and sessions for guests. | `CartItem` (persisted user cart), `Cart` helper class with dynamic price resolution |
| `offers` | Discount coupons, scheduled banners, and real-time festive flash sales. | `Coupon` (percentage/flat discount, min spend, usage limits), `Banner` (scheduling & display order), `FlashSale` (discount %, countdown window, active banner) |
| `orders` | Order creation, guest checkout forms, order line items, status tracking, and notification logs. | `Order` (6-char random hex order number, guest details, pricing breakdown, Shiprocket IDs, notification status), `OrderItem` |
| `payments` | Razorpay order generation, signature verification, and transaction audit trails. | `PaymentTransaction` (Razorpay order ID, payment ID, signature, payload audit) |
| `delivery` | Shiprocket authentication, payload generation, parcel dimensions, and tracking. | `Fulfillment` (AWB tracking, status, courier partner) |
| `pages` | Static informational and compliance pages. | `Page` (dynamic policy pages, About Us, Shipping & Return policy) |

---

## 3. Core Architectural Flows & Patterns

### 3.1 The Hybrid Shopping Cart Flow

To optimize performance while preserving customer carts across devices, the platform employs a **Hybrid Cart Architecture**:

```mermaid
flowchart TD
    User([Customer]) -->|Add to Cart / View Cart| CheckAuth{Is Authenticated?}
    CheckAuth -->|Yes| DBCart[Query CartItem from PostgreSQL]
    CheckAuth -->|No| SessionCart[Query Cart from Django Session]
    DBCart --> LivePrice[Query Live variant.effective_price from DB]
    SessionCart --> LivePrice
    LivePrice --> Render[Render Cart Fragment / Return HTMX]
    
    LoginEvent([Guest Logs In / Signs Up]) --> Signal[merge_session_cart_on_login Signal]
    Signal --> Merge[Merge Session items into CartItem Model]
    Merge --> ClearSession[Clear CART_SESSION_ID from Session]
```

1. **Authenticated Users:** Items are persisted in the `CartItem` model. If a customer adds an item on their mobile phone and opens their laptop later, the cart remains intact.
2. **Guest Users:** Items are kept in the session dictionary (`request.session[settings.CART_SESSION_ID]`).
3. **Session-to-DB Merge:** Upon login or registration, the `user_logged_in` signal triggers `merge_session_cart_on_login` in `app/cart/signals.py`, migrating guest session items into the user's permanent database cart.
4. **Live Database Price Security:** Cart iteration (`_session_iter`, `_db_iter`) and grand total calculation (`_session_total`, `_db_total`) **always re-query the database for `variant.effective_price`**. This prevents security vulnerabilities where an attacker could freeze a promotional price in a stale session cookie.
5. **Quantity Clamping:** All quantities are bounded to `max(1, min(quantity, 99))` and verified against available variant stock.

---

### 3.2 Concurrency-Safe Checkout & Payment Lifecycle

```mermaid
sequenceDiagram
    autonumber
    actor Customer
    participant Checkout as Checkout and Payment Initiation
    participant DB as PostgreSQL (Neon)
    participant Razorpay as Razorpay API
    participant Callback as Payment Callback (payments/views.py)
    participant Webhook as Payment Webhook (payments/views.py)
    participant Worker as Background Daemon Thread
    participant Shiprocket as Shiprocket API
    participant Brevo as Brevo REST API

    Customer->>Checkout: Submit Shipping & Payment Details
    Note over Checkout,DB: Concurrency-Safe Inventory Verification
    Checkout->>DB: transaction.atomic() + select_for_update() on ProductVariant
    Checkout->>DB: Reserve stock and create pending order
    Checkout->>Razorpay: Initiate payment for the order total in INR
    Checkout->>DB: Save Razorpay order ID
    Checkout-->>Customer: Render Payment Modal with razorpay_order_id

    Customer->>Razorpay: Complete Payment (UPI / Card / NetBanking)
    Razorpay-->>Customer: Return payment_id, order_id, signature
    Customer->>Callback: POST payment callback data
    Callback->>DB: Match saved Razorpay order to account or guest session
    Note over Callback: Verify callback signature with Razorpay SDK
    Callback->>Razorpay: Fetch payment details
    alt Captured for matching order and expected INR amount
        Callback->>DB: Mark order as paid
        Callback-->>Customer: Redirect to order confirmation
    else Capture pending or lookup unavailable
        Callback-->>Customer: Show pending screen with verification retry
    else Order, amount, or currency mismatch
        Callback-->>Customer: Reject payment confirmation
    end

    opt Independent payment.captured or order.paid webhook
        Razorpay->>Webhook: Send signed event
        Webhook->>DB: Confirm matching order after verifying event
    end
    Note over Worker,Brevo: Background fulfillment after payment confirmation
    Worker->>Shiprocket: POST Order Payload (Calculated Weight & Dimensions)
    Worker->>Brevo: POST Order Confirmation Email (HTML, Thumbnails, Invoice Link)
    Worker->>DB: Update order.shiprocket_order_id & notification_status
```

1. **Guest & User Checkout:** Both authenticated users and guests can check out using the unified `checkout` view. Guests complete the `GuestCheckoutForm` without forced password setup.
2. **Row Locking (`select_for_update`):** Inside `transaction.atomic()`, all `ProductVariant` rows in the cart are locked using `select_for_update()`. If stock has been exhausted by another customer during the checkout process, the transaction cleanly rolls back and alerts the customer.
3. The browser callback requires the order to belong to the signed-in customer or the guest checkout session. It uses the Razorpay SDK to verify the signature against the saved Razorpay order ID, then checks the payment’s order ID, capture status, amount, and currency with Razorpay. Customers can retry a pending verification without starting another payment.
4. Signed `payment.captured` and `order.paid` events can settle the order even if the browser callback never arrives. Confirmation email and Shiprocket dispatch run in background threads after payment confirmation.

---

### 3.3 Dynamic Shiprocket Package Sizing

Instead of hardcoded box dimensions, package volume and shipping weight are calculated dynamically per order:
* Each `ProductVariant` records `weight_kg`, `length_cm`, `breadth_cm`, and `height_cm`.
* When an order is pushed to Shiprocket in `delivery/utils.py`:
  - Total package weight is the sum of `variant.weight_kg * item.quantity`.
  - Package dimensions take the maximum length/breadth and cumulative stacked height, ensuring accurate courier shipping rates and avoiding carrier weight discrepancies.

---

### 3.4 Rate Limiting & Edge Security

* **Rate Limiting:** Implemented via `django-ratelimit` backed by Redis:
  - User Login: `10 requests/minute` per IP
  - Signup: `5 requests/hour` per IP
  - Coupon Code Application: `20 requests/hour` per IP
  - Graceful degradation: Rate limit violations return HTTP 429 with a custom branded `429.html` template.
* **Input Validation:** Customer phone numbers are strictly validated against Indian mobile patterns (`^[6-9]\d{9}$`).

---

## 4. Deployment & Infrastructure Architecture

```mermaid
graph LR
    User[Internet Traffic] -->|HTTPS 443| Cloudflare[Cloudflare Edge CDN / SSL Proxy]
    Cloudflare -->|HTTP 80| Nginx[Nginx Reverse Proxy on Host]
    Nginx -->|Port 8000| DockerGunicorn[Gunicorn 2 Sync Workers in Docker]
    DockerGunicorn --> WhiteNoise[WhiteNoise Static Middleware]
    DockerGunicorn --> DjangoApp[Django 5.1 Application Core]
    DjangoApp -->|Pooled Connection| NeonDB[(Neon PostgreSQL Cloud)]
    DjangoApp -->|rediss:// TLS| Upstash[(Upstash Redis Cache)]
    DjangoApp -->|HTTPS API| Cloudinary[(Cloudinary Media CDN)]
    DjangoApp -->|HTTPS REST| BrevoAPI[Brevo REST API]
    DjangoApp -->|HTTPS REST| ShiprocketAPI[Shiprocket Logistics]
```

* **Server Hosting:** DigitalOcean Bangalore (`BLR1`) Basic Droplet (1 vCPU, 1 GB RAM + 2 GB Swap file, 25 GB NVMe SSD).
* **Container Build:** Built via multi-stage `Dockerfile`. Node.js 20 is installed during the build stage to compile Tailwind CSS and DaisyUI into `static/css/tailwind.output.css`. Node.js is excluded from runtime.
* **Initialization (`entrypoint.sh`):**
  1. `python manage.py migrate --noinput` runs pending schema migrations.
  2. `python manage.py collectstatic --noinput` builds hash-manifest static files.
  3. `exec gunicorn siddhivinayak.wsgi:application -c /app/gunicorn.conf.py` hands execution to Gunicorn.
* **Healthcheck:** Dedicated `/health/` endpoint returning `HTTP 200 OK` for continuous uptime monitoring.
