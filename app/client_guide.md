# Siddhivinayak Collection — Store Owner & Admin Operations Manual 📖

Welcome to the official administration manual for **Siddhivinayak Collection**. This guide is designed for store owners and administrators to manage daily operations, products, orders, flash sales, and customer communications without needing technical or coding skills.

---

## 1. Accessing the Admin Dashboard

1. Open your browser and navigate to your store URL followed by `/admin`:
   * Example: `https://www.siddhivinayakcollection.in/admin` (or `http://localhost:8000/admin` locally).
2. Enter your administrator username and password.
3. You will be greeted by the modern, responsive **Jazzmin Dashboard**, which gives you quick links to recent orders, inventory counts, and sales metrics.

---

## 2. Managing Products & Inventory

### 2.1 Adding a New Product
1. In the left navigation menu, go to **Catalog > Products** and click **"Add product"** (top right).
2. **Product Names & Descriptions:**
   * Enter the **Name [en]** (English) and **Name [mr]** (Marathi).
   * Enter the **Description [en]** and **Description [mr]**. Both languages are indexed by search engines.
3. **Category:** Choose the product category from the hierarchical dropdown (e.g., *Womens > Sarees > Paithani*).
4. **Base Pricing:** Enter the regular retail price in **Base Price (₹)**.
5. **Return & Exchange Policy:**
   * Check **Is Returnable** if customers can return this item.
   * Check **Is Exchangeable** if size/color exchanges are allowed.
   * *(Items like custom handloom or festive clearance items can be unchecked to disallow returns).*
6. **Images:** Scroll down to the **Product Images** section:
   * Upload high-resolution photos.
   * Mark one photo as **Primary Image** (this will be the main thumbnail on catalog cards).
7. **Variants (Sizes, Colors & Shipping Dimensions):** Scroll to the **Product Variants** table.
   * Click **Add another Product Variant**.
   * Fill in the **Size** (e.g., `M`, `L`, `XL`, `Free Size`) and **Color**.
   * Enter a unique **SKU** (e.g., `SAR-PAI-RED-01`).
   * Enter the current available **Stock** count.
   * **Shipping Dimensions (Crucial for Shiprocket):**
     * **Weight (kg):** e.g., `0.5` for a shirt, `1.2` for a heavy saree.
     * **Length (cm), Breadth (cm), Height (cm):** e.g., `30 × 25 × 5`.
     * *Note: The system uses these dimensions to calculate exact courier shipping rates and avoid courier weight dispute penalties.*
8. Click **Save** at the bottom of the page.

### 2.2 Setting Up Product Discounts
1. Open any product in **Catalog > Products**.
2. In the **Pricing** section:
   * Enter the reduced price in **Sale Price (₹)**.
   * *(Optional)* Set **Sale Start** and **Sale End** dates. The discount will automatically activate and expire at those timestamps.
   * If left blank with a Sale Price entered, the discount runs indefinitely.

### 2.3 Bulk Import & Export via Excel / CSV
1. In **Catalog > Products**, click **"Export"** in the top right corner to download your entire catalog as an Excel/CSV spreadsheet.
2. Edit prices, descriptions, or inventory numbers directly in Excel.
3. Click **"Import"** to re-upload the spreadsheet and update hundreds of items in seconds.

---

## 3. Managing Orders & Logistics

### 3.1 Reviewing Incoming Orders
1. Go to **Orders > Orders**.
2. The orders list displays:
   * **Order Number** (e.g., `#SC-20261017-A1B2C3`)
   * **Customer Details** (Name, Phone number, Email, and whether ordered as Guest or Registered user)
   * **Total Amount**
   * **Payment Status** (`Paid`, `Pending`, `Failed`, `Refunded`)
   * **Order Status** (`Pending`, `Paid`, `Processing`, `Shipped`, `Delivered`, `Cancelled`)
   * **Email Notification Status** (Confirmed, Resent, or Error log)
3. Click any order number to inspect ordered items, delivery addresses, applied coupons, and payment IDs.

### 3.2 1-Click "Resend Confirmation Email"
If a customer claims they entered the wrong email or did not receive their invoice:
1. **Option A (From Orders List):** Click the blue **"Resend Email"** button directly in the order row.
2. **Option B (Inside Order Details):** Open the order and click the **"Resend Order Confirmation Email"** button in the top action bar.
3. The system will immediately dispatch the luxury HTML email (containing item thumbnails, pricing breakdown, tracking links, and PDF invoice) and record the timestamp in the order's notification log.

### 3.3 Shiprocket Automated Fulfillment
1. When an online payment is confirmed by Razorpay, the order is **automatically pushed to your Shiprocket account**.
2. Open the order in the Admin panel to view:
   * **Shiprocket Order ID**
   * **Shiprocket Shipment ID**
   * **AWB Tracking Number**
3. Once Shiprocket assigns a courier (e.g., Blue Dart, Delhivery, DTDC), the tracking link becomes active on the customer's order history page.

### 3.4 Refunds for cancelled orders

1. In **Orders > Orders**, select **Cancellation refunds > Refund pending**. This list includes cancellations with a Razorpay payment ID. Check for an existing shipment and stop it in Shiprocket if necessary.
2. Match the payment ID, order ID and amount in Razorpay. Check for refunds already in progress or completed. Staff issue the outstanding refund in Razorpay to the original payment method.
3. Leave the order cancelled while the refund is pending. A verified full refund event changes its status to **Refunded**. For several partial refunds or a missed event, set **Refunded** manually once Razorpay confirms the entire amount has been refunded.
4. Check **Cancelled without a payment ID** for older orders or missing payment references. Use the order number to reconcile the payment with Razorpay before issuing any refund.

---

## 4. Festive Flash Sales & Marketing

### 4.1 Creating a Festive Flash Sale (with Real-Time Countdown Timer)
1. In the left menu, go to **Offers > Flash Sales** and click **"Add flash sale"**.
2. **Title:** Enter the sale headline (e.g., *Diwali Mahabachat Sale*, *Ganesh Utsav Special*).
3. **Discount Percentage:** Enter the global sale discount (e.g., `25` for 25% off).
4. **Sale Start & Sale End:** Pick the date and time when the sale begins and ends.
5. **Banner:** Select or upload a promotional festival banner image.
6. **Active:** Check **Is Active**.
7. Click **Save**.
8. **What Happens on the Website:**
   * A dynamic countdown banner immediately appears on the homepage and catalog headers displaying days, hours, minutes, and seconds remaining.
   * Product badges highlight the flash discount percentage.
   * Once the countdown timer reaches zero, the sale banner and special pricing automatically deactivate.

### 4.2 Creating Promotional Discount Coupons
1. Go to **Offers > Coupons** and click **"Add coupon"**.
2. **Code:** Enter the uppercase coupon code (e.g., `FESTIVE20`, `WELCOME500`).
3. **Discount Type:** Choose **Percentage** (e.g., 15%) or **Fixed Amount** (e.g., ₹500 off).
4. **Discount Value:** Enter the numeric value.
5. **Minimum Order Value:** *(Optional)* Require customers to spend at least ₹1,499 to redeem.
6. **Usage Limits:**
   * **Max Usage Limit:** Limit total global redemptions (e.g., first 100 customers).
   * **Max Per User:** Prevent repeat abuse (e.g., `1` use per customer).
7. **Validity Window:** Set the valid from and valid until dates.
8. Click **Save**.

### 4.3 Managing Homepage Banners
1. Go to **Offers > Banners** and click **"Add banner"**.
2. Upload a wide landscape image (Recommended size: **1920 × 600 pixels**, optimized under 500 KB).
3. **Target URL:** Provide the link where customers should be sent upon clicking the banner (e.g., `/en/shop/?category=sarees`).
4. **Display Order:** Enter `0` for the first slide, `1` for the second, `2` for the third.
5. Set start/end dates if this banner should automatically expire after a festival.

---

## 5. Bilingual Content Management (English & Marathi)

The store provides full English and Marathi localization.
* When editing **Categories** or **Products**, fill in both `[en]` and `[mr]` fields.
* If a Marathi field is left blank, the system automatically falls back to English so customers never see empty text.
* Customers can switch between English and Marathi at any time using the language selector in the website header or mobile drawer.

---

## 6. Daily Administrative Checklist

| Time | Task | Where to go |
|---|---|---|
| **Morning** | Check new orders marked `Paid` and confirm Shiprocket AWB status. | **Orders > Orders** |
| **Noon** | Review low-stock variants and restock quantities. | **Catalog > Products** |
| **Festivals** | Schedule Flash Sales and activate holiday discount coupons. | **Offers > Flash Sales** & **Coupons** |
| **Weekly** | Export inventory spreadsheet backup. | **Catalog > Products > Export** |

---
*For technical assistance, server configurations, or payment gateway account updates, please contact the development team.*
