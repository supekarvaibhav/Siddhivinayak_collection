# Siddhivinayak Collection - Architecture & Tech Stack 🏗️

This document outlines the technical design, patterns, and architecture of the Siddhivinayak Collection e-commerce platform.

## 1. Tech Stack Overview

### Backend
* **Core Framework:** Django 5.1 (Python 3.12)
* **Database:** PostgreSQL (Neon.tech serverless)
* **ORM:** Django ORM with `select_related` and `prefetch_related` optimizations for heavy catalog queries.
* **Cache:** Upstash Redis / Django `LocMemCache` for session storage and caching heavy homepage queries.

### Frontend
* **HTML Generation:** Django Server-Side Rendering (SSR) via Templates.
* **Styling:** Tailwind CSS + DaisyUI (loaded via CDN for simplicity, removing build-step complexity).
* **Dynamic Interactions:** HTMX (AJAX interactions like Add-to-Cart and Search without page reloads).
* **Icons:** Phosphor Icons or Heroicons (SVG inline).
* **Multi-language:** Handled via `django-modeltranslation` rendering `en` or `mr` prefixes.

### Integrations
* **Media Management:** Cloudinary via `django-cloudinary-storage` (Auto-converts images to WebP).
* **Payment Gateway:** Razorpay API (Checkout & Webhooks).
* **Shipping:** Shiprocket API (Token-based Auth cached in Redis).
* **Email:** Brevo SMTP backend for transactional emails.

---

## 2. Django App Structure

The monolithic architecture is divided into decoupled Django Apps:

| App | Responsibility | Key Models |
|---|---|---|
| `accounts` | Custom user models and authentication logic. | `CustomUser`, `Address` |
| `catalog` | Products, variants, inventory, categories. | `Product`, `Category`, `ProductVariant`, `ProductImage` |
| `cart` | Shopping cart logic (Session-based, no DB models). | None (Uses Redis/Sessions) |
| `offers` | Discount logic and homepage banners. | `Coupon`, `Banner` |
| `orders` | Customer order history and status tracking. | `Order`, `OrderItem` |
| `payments` | Razorpay integration and transactions. | `PaymentTransaction` |
| `delivery` | Shiprocket logic and fulfillment tracking. | `Fulfillment` |
| `pages` | Static content (About Us, Contact, Policies). | `Page` |

---

## 3. Data Flow & Patterns

### 3.1 The Cart Flow (Session-based)
To maintain high performance and prevent DB bloat, the shopping cart is **not** stored in PostgreSQL.
1. When a user clicks "Add to Cart", HTMX sends a POST request to the `cart` app.
2. The cart app uses Django's Session framework (backed by Redis or LocMemCache) to store `variant_id` and `quantity`.
3. Cart template fragments are re-rendered and swapped directly into the DOM by HTMX.

### 3.2 The Checkout & Payment Flow
1. User clicks "Checkout". The `orders` app creates an `Order` with status `PENDING`.
2. The `payments` app generates a Razorpay Order ID.
3. User completes payment on the frontend Razorpay modal.
4. Razorpay sends a `POST` to our callback URL with payment signatures.
5. **Critical Path (`payments/services.py`)**: 
   - Uses `transaction.atomic()` and `select_for_update()` to lock rows.
   - Deducts product variant stock.
   - Updates order status to `PAID`.
   - Fires email confirmation.
   - Pushes order to Shiprocket.

### 3.3 Multilingual Content
* We use `django-modeltranslation` which automatically creates localized database columns (e.g., `name_en`, `name_mr` for `Product.name`).
* URL routing includes language prefixes (`/en/` and `/mr/`).
* Templates use standard Django `{% trans %}` tags for UI strings.

---

## 4. Deployment Architecture

The application is deployed on **Railway.app**:
* **Builder:** Nixpacks (auto-detects Python and installs `requirements.txt`).
* **Start Command:** Uses `Procfile` (`gunicorn siddhivinayak.wsgi`).
* **Static Files:** Django's `collectstatic` runs on build, served by WhiteNoise middleware.
* **Environment Variables:** All secrets are securely injected at runtime by Railway, not stored in codebase.
