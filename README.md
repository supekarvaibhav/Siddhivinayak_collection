# Siddhivinayak Collection 🥻

An enterprise-grade, bilingual (English/Marathi) e-commerce platform built for **Siddhivinayak Collection** — specializing in premium Indian fashion across Kids, Mens, Womens, Sarees, and Handloom.

Built for high conversion, lightning-fast page loads, bulletproof inventory concurrency, dynamic logistics, and low operational cost.

---

## 🏗 Project Architecture & Tech Stack

### Core Frameworks & Runtime
* **Backend:** Django 5.1 (Python 3.12)
* **Application Server:** Gunicorn with 2 synchronous workers (`gunicorn.conf.py`), optimized for memory-efficient execution behind Nginx reverse proxy
* **Frontend:** Django Templates (SSR) + [HTMX](https://htmx.org/) (dynamic DOM fragments without full-page reloads) + [Alpine.js](https://alpinejs.dev/) (lightweight frontend UI state)
* **Styling & Design System:** Tailwind CSS + DaisyUI (pre-compiled and minified at Docker build time via Node.js 20, zero runtime overhead)
* **Icons:** Bootstrap Icons (`bi`)
* **Database:** Cloud PostgreSQL (Hosted on [Neon.tech](https://neon.tech/))
* **Media & CDN:** [Cloudinary](https://cloudinary.com/) (automatic WebP format conversion, image transformations, and global CDN delivery)
* **Cache & Sessions:** [Upstash Redis](https://upstash.com/) (Serverless Redis over TLS) with automatic `LocMemCache` development fallback
* **Static Asset Delivery:** [WhiteNoise](http://whitenoise.evans.io/) with strict hash manifests and gzip/brotli compression
* **Reverse Proxy & Edge:** Nginx reverse proxy on Ubuntu 24.04 Droplet (Bangalore `BLR1`) + Cloudflare CDN (Full Strict SSL, Bot Fight Mode, Auto-Minify)

### Commerce & Third-Party Integrations
* Razorpay accepts UPI, cards, NetBanking, and wallets. The browser callback checks the payment against the Razorpay order saved for the current customer or guest session.
* **Logistics & Delivery:** [Shiprocket API](https://www.shiprocket.in/) with dynamic parcel weight and dimension calculation (`weight_kg`, `length_cm`, `breadth_cm`, `height_cm`) and background thread order dispatch.
* **Transactional Email:** [Brevo](https://www.brevo.com/) REST API via `django-anymail[brevo]` over HTTPS (Port 443 — immune to cloud PaaS SMTP port blocks) featuring responsive luxury HTML templates, order item thumbnail previews, tax/discount breakdowns, PDF invoice download links, and direct WhatsApp customer support.
* Customers can sign in with email and password or Google via `django-allauth`. Guests can browse and add items to their cart.
* **Offers & Promotions:** Real-time Festive Flash Sales engine with dynamic countdown timers, cart coupons (percentage & flat discount with minimum spend limits), and scheduled promotional banners.
* **SEO & Analytics:** Rich Open Graph tags, Schema.org JSON-LD structured data for Google Shopping, dynamic `/sitemap.xml`, and `/robots.txt`.
* **Security:** `django-ratelimit` protection on authentication and coupon endpoints, atomic inventory deduction with `select_for_update()`, strict CSRF validation, and 10-digit Indian phone validation.

---

## 📁 Repository Structure

```text
Siddhivinayak_collection/
├── app/                        # Main Django source code directory
│   ├── manage.py
│   ├── siddhivinayak/          # Project config (settings, wsgi, asgi, urls)
│   ├── accounts/               # Custom user model, addresses, wishlist, auth views
│   ├── catalog/                # Categories (MPTT), products, variants, dimensions, images
│   ├── cart/                   # Hybrid cart (DB-backed for users, session for guests)
│   ├── orders/                 # Order processing, line items, status tracking, emails
│   ├── payments/               # Razorpay integration, callbacks, webhook handlers
│   ├── delivery/               # Shiprocket API integration & parcel dimension calculations
│   ├── offers/                 # Flash sales with countdown timers, coupons, banners
│   ├── pages/                  # Static policy pages (Shipping, Returns, About, Contact)
│   ├── templates/              # HTML templates (Tailwind + HTMX + Alpine.js)
│   ├── static/                 # CSS (pre-built output), JS, and store images
│   └── client_guide.md         # Store owner operations & admin manual
├── Dockerfile                  # Multi-stage production build (Node 20 CSS + Python 3.12)
├── entrypoint.sh               # Container startup script (migrations, collectstatic, gunicorn)
├── gunicorn.conf.py            # Gunicorn process manager & worker configuration
├── railway.toml                # Railway cloud deployment configuration
├── docker-compose.yml          # Local containerized development environment
├── package.json                # Tailwind CSS & DaisyUI build pipeline
├── requirements.txt            # Python dependencies
├── .env.example                # Template for environment configuration
├── ARCHITECTURE.md             # Deep-dive technical system design
├── SCALING.md                  # Scaling playbook, performance roadmap & tech upgrades
├── CONTRIBUTING.md             # Collaboration workflow & branching standards
└── MIGRATION_LOCK.md           # Database migration concurrency lock file
```

---

## 🚀 Local Development Setup

### Prerequisites
1. Copy `.env.example` to `app/.env` (or root `.env`) and fill in your credentials (Neon Database URL, Cloudinary, Razorpay, Brevo API key).
2. Set `USE_LOCAL_CACHE=True` in `.env` if you do not want to run a local Redis instance.

### Option A: Using Anaconda (Recommended for Windows)
1. Open Anaconda Prompt / PowerShell:
   ```bash
   conda create -n siddhivinayak_env python=3.12 -y
   conda activate siddhivinayak_env
   ```
2. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Navigate to the `app` directory:
   ```bash
   cd app
   ```
4. Run migrations and launch the development server:
   ```bash
   python manage.py migrate
   python manage.py runserver
   ```
5. Open [http://127.0.0.1:8000/en/](http://127.0.0.1:8000/en/) in your browser.

### Option B: Using Python Virtual Environment (`venv`)
```bash
python -m venv venv
# On Windows:
venv\Scripts\activate
# On Linux/macOS:
source venv/bin/activate

pip install -r requirements.txt
cd app
python manage.py migrate
python manage.py runserver
```

### Option C: Using Docker
```bash
docker compose up --build
```
The site will be available at [http://localhost:8000/en/](http://localhost:8000/en/).

---

## 🛍 Key Features & Workflows

### 1. Hybrid Shopping Cart
* **Authenticated Customers:** Stored in the database (`CartItem` model) so shopping carts survive across multiple devices and browser sessions.
* **Guest Customers:** Stored in the Django session.
* **Automatic Merge:** When a guest logs in or registers, a custom signal handler (`merge_session_cart_on_login`) automatically merges session items into their database cart.
* **Live Database Pricing:** Cart totals are always calculated dynamically against `variant.effective_price` from PostgreSQL, eliminating price-tampering or stale session vulnerabilities.

### 2. Checkout
* Customers sign in or register before checkout. Their guest cart merges into their account, where they can choose a shipping address and apply a coupon.
* Row-locking with `transaction.atomic()` and `select_for_update()` ensures variant stock can never be oversold even under high concurrent traffic.

### 3. Non-Blocking Order Fulfillment
* The browser callback verifies the Razorpay signature and confirms that Razorpay captured the order’s expected INR amount. If the lookup is unavailable or capture is pending, the customer sees a pending screen and can retry verification.
* A signed `payment.captured` or `order.paid` webhook can confirm the order even if the customer closes the browser. After payment confirmation, the app sends the order email and dispatches the shipment to Shiprocket in the background.

### 4. Festive Flash Sales & Dynamic Discounts
* Schedule festive promotional sales with customizable discount percentages or flat discounts.
* Real-time JavaScript countdown timer on product and catalog pages driving purchase urgency.

---

## 🔒 Production Deployment (DigitalOcean + Cloudflare)

The platform is deployed on a **DigitalOcean Basic Droplet in Bangalore (`BLR1`)** running Ubuntu 24.04 with Docker Compose, Nginx, and Cloudflare CDN:

* **Server Specs:** 1 vCPU, 1 GB RAM + 2 GB Swap file, 25 GB NVMe SSD ($6/month).
* **Reverse Proxy:** Host-level Nginx passing requests to Docker Gunicorn on `127.0.0.1:8000`.
* **CDN & Edge Security:** Cloudflare Edge with Full (Strict) SSL, Bot Fight Mode, and edge caching for static assets.
* **Database:** Serverless PostgreSQL on Neon.tech (with `conn_max_age=0` optimized for PgBouncer connection pooling).
* **Startup:** `entrypoint.sh` executes migrations (`python manage.py migrate --noinput`), gathers static assets (`python manage.py collectstatic --noinput`), and launches Gunicorn with 2 workers.

### Deploying code updates

Push a feature branch and open a pull request against `main` for the other developer to review and merge. GitHub Actions builds the Docker image, collects static files and runs the Django test suite on pull requests and pushes to `main`.

After the tests pass on `main`, the deployment job checks that the server is on the tested commit, rebuilds the web container and waits for its `/health/` endpoint to return `OK`. If startup times out, inspect the web container logs for migration, static file or Gunicorn errors.

---

## 📖 Documentation Index

* **[Architecture & Technical Design (ARCHITECTURE.md)](ARCHITECTURE.md)**: Deep dive into the data models, caching layers, payment callback flows, and background tasks.
* **[Scaling & Performance Roadmap (SCALING.md)](SCALING.md)**: Infrastructure evolution (Upstash, Celery, DigitalOcean/AWS, SMS/WhatsApp integrations, PostHog, Search).
* **[Client Admin Guide (app/client_guide.md)](app/client_guide.md)**: Easy non-technical operating guide for the store owner (inventory, flash sales, 1-click email resend, Shiprocket tracking).
* **[Collaboration Guide (CONTRIBUTING.md)](CONTRIBUTING.md)**: Branching strategy, PR guidelines, and team file ownership.
* **[Migration Lock (MIGRATION_LOCK.md)](MIGRATION_LOCK.md)**: Team coordination protocol to avoid database migration conflicts.
