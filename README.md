# Siddhivinayak Collection 🥻

An enterprise-grade, bilingual (English/Marathi) e-commerce platform built for Siddhivinayak Collection (clothing for Kids, Mens, Womens, Sarees, and Handloom).

## 🏗 Project Architecture & Tech Stack

This project is built for speed, SEO, and low operational cost, running on modern PaaS infrastructure.

### Core Stack
* **Backend Framework:** Django 5.1 (Python 3.12)
* **Frontend:** Django Templates + HTMX (for dynamic interactions) + Tailwind CSS & DaisyUI
* **Database:** PostgreSQL (Hosted on Neon.tech)
* **Media Storage:** Cloudinary (Automatic image optimization & CDN)
* **Cache & Sessions:** Upstash Redis (Serverless Redis) / LocalMemCache fallback

### Third-Party Integrations
* **Payments:** Razorpay (UPI, Cards, NetBanking)
* **Shipping/Logistics:** Shiprocket API (Auto-order pushing & tracking)
* **Emails:** Brevo SMTP (Transactional emails like order confirmation)

---

## 📁 Repository Structure

```text
Siddhivinayak_collection/
├── app/                        # Main Django source code directory
│   ├── manage.py
│   ├── siddhivinayak/          # Django project config (settings, wsgi, asgi, urls)
│   ├── accounts/               # Custom user model & authentication
│   ├── catalog/                # Products, categories, variants, inventory
│   ├── cart/                   # Session-based shopping cart
│   ├── orders/                 # Order processing & models
│   ├── payments/               # Razorpay integration & webhook handlers
│   ├── delivery/               # Shiprocket API integration
│   ├── offers/                 # Discount coupons & homepage banners
│   ├── pages/                  # Static pages
│   ├── templates/              # HTML templates (Tailwind + HTMX)
│   └── client_guide.md         # Manual for the store owner (admin usage)
├── README.md                   # This file
├── SCALING.md                  # Comprehensive roadmap for future scaling & tech upgrades
├── CONTRIBUTING.md             # Git branching strategy & contribution rules
├── railway.toml                # Railway deployment configuration (Nixpacks)
├── Procfile                    # Deployment process configuration
├── docker-compose.yml          # Local Docker development environment
└── requirements.txt            # Python dependencies
```

---

## 🚀 Local Development Setup

You can run this project locally using either **Docker** or standard **Python Virtual Environment**.

### Prerequisites
* You must copy `.env.example` to `.env` and fill in the required keys (Neon Database URL, Cloudinary, Razorpay, Shiprocket).
* Ensure `USE_LOCAL_CACHE=True` in `.env` if you don't want to set up Redis locally.

### Option A: Using Docker (Recommended)
1. Ensure Docker Desktop is running.
2. Build and start the container:
   ```bash
   docker compose up --build
   ```
3. The site will be available at `http://localhost:8000`.

### Option B: Using Python Virtual Environment
1. Navigate to the `app` directory:
   ```bash
   cd app
   ```
2. Create and activate a virtual environment:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```
3. Install dependencies:
   ```bash
   pip install -r ../requirements.txt
   ```
4. Run migrations and start server:
   ```bash
   python manage.py migrate
   python manage.py runserver
   ```

---

## 📖 Documentation Reference

* **[Scaling & Future Roadmap (SCALING.md)](SCALING.md)**: Details 21 specific technical upgrades (CDN, Analytics, SMS integrations, Search) prioritized by cost and impact.
* **[Client Admin Guide (app/client_guide.md)](app/client_guide.md)**: A non-technical guide for store owners on how to manage products, coupons, and orders via the Django Admin panel.
* **[Contributing Guide (CONTRIBUTING.md)](CONTRIBUTING.md)**: Standard operating procedures for branching, merging, and PRs.

---

## 🔒 Deployment (Railway)

This repository is configured for automatic deployment on [Railway.app](https://railway.app). 
1. **Config:** Railway uses `railway.toml` and defaults to Nixpacks.
2. **Process:** It automatically detects `requirements.txt` and uses the `Procfile` for startup commands.
3. **Environment:** All variables in `.env.example` must be configured in the Railway project dashboard.
