# Siddhivinayak Collection — Store Management Guide

Welcome to the admin guide for Siddhivinayak Collection. This guide will show you how to manage your online store without needing any coding skills.

## 1. Accessing the Admin Dashboard

1. Go to your website and add `/admin` to the end of the URL (e.g., `www.siddhivinayakcollection.com/admin`).
2. Log in with your admin credentials.

---

## 2. Managing Products & Inventory

### Adding a New Product
1. Go to **Catalog > Products** and click **"Add product"**.
2. Fill in the English and Marathi names and descriptions.
3. Set the **Category** and **Base Price**.
4. **Images:** Scroll down to the *Product Images* section to upload photos. Check "Primary Image" for the main thumbnail.
5. **Variants (Sizes/Colors):** Scroll down to the *Product Variants* section. For each size/color combination (e.g., "L - Red"), add a new row. Set the **Stock** quantity and a unique **SKU**.
6. Click **Save**.

### Setting Up a Sale (Discounts)
1. Edit a product.
2. In the **Pricing** section, enter a **Sale Price** (this must be lower than the base price).
3. Select a **Sale Start** and **Sale End** date. The discount will automatically apply and disappear on these exact dates. If you leave them blank, the sale starts immediately and runs forever.

### Bulk Import/Export via Excel (CSV)
1. Go to **Catalog > Products**.
2. Click **"Import"** in the top right corner.
3. Upload your CSV spreadsheet to add hundreds of products at once.
4. You can also click **"Export"** to download your entire inventory, update prices or stock in Excel, and re-import it.

---

## 3. Managing Orders & Shipping

### Viewing Orders
1. Go to **Orders > Orders**.
2. Here you can see a list of all purchases, customer details, and payment status.
3. Click on an order number to see the exact items purchased.

### Shipping with Shiprocket
1. When an order is marked as **Paid**, our system automatically pushes it to your Shiprocket account.
2. Open the order in the Django admin to see the **AWB Number** and **Shiprocket Shipment ID**.
3. Customers can track their orders directly on your website using this integration.

---

## 4. Offers & Banners

### Changing the Homepage Banners
1. Go to **Offers > Banners** and click **"Add banner"**.
2. Upload a wide image (Recommended: 1920×600 px).
3. Optionally, set a link (so customers can click the banner to go to a specific product or category).
4. Set a **Start/End Date** if you want the banner to automatically appear for a festival (e.g., Diwali Sale) and disappear when it's over.
5. Use **Display Order** (0, 1, 2) to control which banner shows first.

### Creating Discount Coupons
1. Go to **Offers > Coupons** and click **"Add coupon"**.
2. Enter a **Code** (e.g., `WELCOME10`).
3. Choose either **Percentage** (e.g., 10%) or **Fixed Amount** (e.g., ₹200 off).
4. You can restrict the coupon by setting a **Minimum Order Value** or a **Usage Limit** (e.g., only the first 50 customers can use it).
5. Click **Save**.

---

## 5. Bilingual Support (English & Marathi)

Your website supports two languages out of the box. 
When adding Categories or Products in the Admin panel, you will see two fields for names and descriptions (e.g., `Name [en]` and `Name [mr]`). 
Fill out both so that customers switching to Marathi will see the localized text.
