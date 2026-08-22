/**
 * Siddhivinayak Collection — Main JavaScript
 * Vanilla JS for interactivity: navbar scroll, cart AJAX, wishlist, alerts.
 */

document.addEventListener('DOMContentLoaded', () => {
    initNavbarScroll();
    initAutoAlertDismiss();
    initQuantityInputs();
    initGalleryThumbs();
    initAddToCartAjax();
    initWishlistToggle();
});

// ── Navbar scroll effect ──
function initNavbarScroll() {
    const navbar = document.querySelector('.navbar-custom');
    if (!navbar) return;

    window.addEventListener('scroll', () => {
        if (window.scrollY > 50) {
            navbar.classList.add('scrolled');
        } else {
            navbar.classList.remove('scrolled');
        }
    });
}

// ── Auto-dismiss flash messages ──
function initAutoAlertDismiss() {
    const alerts = document.querySelectorAll('.alert-container .alert');
    alerts.forEach(alert => {
        setTimeout(() => {
            alert.style.transition = 'opacity 0.4s ease, transform 0.4s ease';
            alert.style.opacity = '0';
            alert.style.transform = 'translateX(100%)';
            setTimeout(() => alert.remove(), 400);
        }, 4000);
    });
}

// ── Quantity +/- buttons ──
function initQuantityInputs() {
    document.querySelectorAll('.quantity-input').forEach(wrapper => {
        const input = wrapper.querySelector('input');
        const btnMinus = wrapper.querySelector('[data-action="minus"]');
        const btnPlus = wrapper.querySelector('[data-action="plus"]');
        const max = parseInt(input.dataset.max) || 99;

        if (btnMinus) {
            btnMinus.addEventListener('click', () => {
                let val = parseInt(input.value) || 1;
                if (val > 1) {
                    input.value = val - 1;
                    input.dispatchEvent(new Event('change'));
                }
            });
        }
        if (btnPlus) {
            btnPlus.addEventListener('click', () => {
                let val = parseInt(input.value) || 1;
                if (val < max) {
                    input.value = val + 1;
                    input.dispatchEvent(new Event('change'));
                }
            });
        }
    });
}

// ── Product gallery thumbnail selector ──
function initGalleryThumbs() {
    const mainImage = document.getElementById('gallery-main-image');
    const thumbs = document.querySelectorAll('.product-gallery-thumbs img');

    thumbs.forEach(thumb => {
        thumb.addEventListener('click', () => {
            if (mainImage) {
                mainImage.src = thumb.dataset.full || thumb.src;
                thumbs.forEach(t => t.classList.remove('active'));
                thumb.classList.add('active');
            }
        });
    });
}

// ── AJAX Add to Cart ──
function initAddToCartAjax() {
    document.querySelectorAll('.add-to-cart-form').forEach(form => {
        form.addEventListener('submit', async (e) => {
            e.preventDefault();
            const formData = new FormData(form);
            const btn = form.querySelector('button[type="submit"]');
            const originalText = btn.innerHTML;

            btn.disabled = true;
            btn.innerHTML = '<span class="spinner-border spinner-border-sm"></span>';

            try {
                const response = await fetch(form.action, {
                    method: 'POST',
                    body: formData,
                    headers: {
                        'X-Requested-With': 'XMLHttpRequest',
                        'X-CSRFToken': formData.get('csrfmiddlewaretoken'),
                    },
                });

                const data = await response.json();

                if (data.success) {
                    // Update cart badge
                    updateCartBadge(data.cart_count);
                    showToast(data.message, 'success');
                } else if (data.error) {
                    showToast(data.error, 'danger');
                }
            } catch (err) {
                console.error('Add to cart error:', err);
            } finally {
                btn.disabled = false;
                btn.innerHTML = originalText;
            }
        });
    });
}

// ── AJAX Wishlist Toggle ──
function initWishlistToggle() {
    document.querySelectorAll('.wishlist-toggle').forEach(btn => {
        btn.addEventListener('click', async (e) => {
            e.preventDefault();
            const url = btn.dataset.url;
            const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]')?.value
                || getCookie('csrftoken');

            try {
                const response = await fetch(url, {
                    method: 'POST',
                    headers: {
                        'X-Requested-With': 'XMLHttpRequest',
                        'X-CSRFToken': csrfToken,
                    },
                });

                const data = await response.json();
                const icon = btn.querySelector('i, svg');

                if (data.added) {
                    btn.classList.add('active');
                    if (icon) icon.classList.replace('bi-heart', 'bi-heart-fill');
                    showToast('Added to wishlist!', 'success');
                } else {
                    btn.classList.remove('active');
                    if (icon) icon.classList.replace('bi-heart-fill', 'bi-heart');
                    showToast('Removed from wishlist.', 'info');
                }
            } catch (err) {
                console.error('Wishlist toggle error:', err);
            }
        });
    });
}

// ── Utility: Update cart badge count ──
function updateCartBadge(count) {
    const badges = document.querySelectorAll('.cart-badge');
    badges.forEach(badge => {
        badge.textContent = count;
        if (count > 0) {
            badge.style.display = 'flex';
        } else {
            badge.style.display = 'none';
        }
    });
}

// ── Utility: Show toast notification ──
function showToast(message, type = 'success') {
    let container = document.querySelector('.alert-container');
    if (!container) {
        container = document.createElement('div');
        container.className = 'alert-container';
        document.body.appendChild(container);
    }

    const alert = document.createElement('div');
    alert.className = `alert alert-${type} alert-dismissible fade show`;
    alert.innerHTML = `
        ${message}
        <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
    `;
    container.appendChild(alert);

    setTimeout(() => {
        alert.style.transition = 'opacity 0.4s ease, transform 0.4s ease';
        alert.style.opacity = '0';
        alert.style.transform = 'translateX(100%)';
        setTimeout(() => alert.remove(), 400);
    }, 4000);
}

// ── Utility: Get CSRF cookie ──
function getCookie(name) {
    const cookies = document.cookie.split(';');
    for (let cookie of cookies) {
        cookie = cookie.trim();
        if (cookie.startsWith(name + '=')) {
            return decodeURIComponent(cookie.substring(name.length + 1));
        }
    }
    return '';
}

// ── Size/Color variant selector ──
document.addEventListener('click', (e) => {
    // Size selection
    if (e.target.closest('.size-option:not(.out-of-stock)')) {
        const btn = e.target.closest('.size-option');
        const container = btn.closest('.size-options');
        container.querySelectorAll('.size-option').forEach(s => s.classList.remove('selected'));
        btn.classList.add('selected');

        // Update hidden input if present
        const hiddenInput = document.getElementById('selected-size');
        if (hiddenInput) hiddenInput.value = btn.dataset.size;

        // Update variant selection
        updateVariantSelection();
    }

    // Color selection
    if (e.target.closest('.color-swatch')) {
        const btn = e.target.closest('.color-swatch');
        const container = btn.closest('.color-options');
        container.querySelectorAll('.color-swatch').forEach(s => s.classList.remove('selected'));
        btn.classList.add('selected');

        const hiddenInput = document.getElementById('selected-color');
        if (hiddenInput) hiddenInput.value = btn.dataset.color;

        // Update variant selection
        updateVariantSelection();
    }
});

function updateVariantSelection() {
    const sizeEl = document.querySelector('.size-option.selected');
    const colorEl = document.querySelector('.color-swatch.selected');
    const variantInput = document.getElementById('variant-id');
    const addToCartBtn = document.getElementById('add-to-cart-btn');

    if (!sizeEl || !colorEl || !variantInput) return;

    const size = sizeEl.dataset.size;
    const color = colorEl.dataset.color;

    // Look up variant from the data attributes
    const variantsData = document.getElementById('variants-data');
    if (!variantsData) return;

    try {
        const variants = JSON.parse(variantsData.textContent);
        const match = variants.find(v => v.size === size && v.color === color);

        if (match) {
            variantInput.value = match.id;
            if (addToCartBtn) {
                addToCartBtn.disabled = match.stock <= 0;
                if (match.stock <= 0) {
                    addToCartBtn.textContent = 'Out of Stock';
                } else {
                    addToCartBtn.innerHTML = '<i class="bi bi-bag-plus"></i> Add to Cart';
                }
            }
            // Update price display
            const priceEl = document.getElementById('variant-price');
            if (priceEl && match.price) {
                priceEl.textContent = '₹' + match.price;
            }
        }
    } catch (e) {
        console.error('Variant data parse error:', e);
    }
}
