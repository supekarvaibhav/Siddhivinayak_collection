"""
Offers models — homepage banners and coupon codes.

Banners are fully manageable by the client via Django admin.
Coupons support percentage and fixed-amount discounts with
date range and minimum order validation.
"""
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class BannerManager(models.Manager):
    def active(self):
        """Return banners that are currently active and within date range."""
        now = timezone.now()
        return self.filter(is_active=True).filter(
            models.Q(start_date__isnull=True) | models.Q(start_date__lte=now),
            models.Q(end_date__isnull=True) | models.Q(end_date__gte=now),
        ).order_by('display_order')


class Banner(models.Model):
    """
    Homepage banner/slider image.
    The client can add, remove, and reorder these from Django admin
    without any code changes.
    """

    title = models.CharField(
        _('title'), max_length=200, blank=True,
        help_text=_('Internal label (not shown to customers).')
    )
    image = models.ImageField(
        _('banner image'), upload_to='banners/',
        help_text=_('Recommended: 1920×900 px, JPG or WebP.')
    )
    image_mobile = models.ImageField(
        _('mobile banner'), upload_to='banners/mobile/', blank=True,
        help_text=_('Optional mobile-optimized image. 800×800 px.')
    )
    link_url = models.URLField(
        _('link URL'), blank=True,
        help_text=_('Where the banner links to when clicked (optional).')
    )
    is_active = models.BooleanField(_('active'), default=True)
    display_order = models.PositiveIntegerField(_('display order'), default=0)
    start_date = models.DateTimeField(
        _('start date'), null=True, blank=True,
        help_text=_('Banner starts showing at this date. Leave blank for immediate.')
    )
    end_date = models.DateTimeField(
        _('end date'), null=True, blank=True,
        help_text=_('Banner stops showing after this date. Leave blank for no end.')
    )

    objects = BannerManager()

    class Meta:
        verbose_name = _('banner')
        verbose_name_plural = _('banners')
        ordering = ['display_order']

    def __str__(self):
        return self.title or f'Banner #{self.pk}'


class Coupon(models.Model):
    """Discount coupon code for checkout."""

    class DiscountType(models.TextChoices):
        PERCENTAGE = 'percentage', _('Percentage')
        FIXED = 'fixed', _('Fixed Amount')

    code = models.CharField(
        _('coupon code'), max_length=30, unique=True,
        help_text=_('Uppercase code customers enter at checkout.')
    )
    discount_type = models.CharField(
        _('discount type'), max_length=10,
        choices=DiscountType.choices, default=DiscountType.PERCENTAGE,
    )
    discount_value = models.DecimalField(
        _('discount value'), max_digits=10, decimal_places=2,
        help_text=_('Percentage (e.g. 10 for 10%) or fixed amount in ₹.')
    )
    min_order_value = models.DecimalField(
        _('minimum order value'), max_digits=10, decimal_places=2,
        null=True, blank=True,
        help_text=_('Coupon only works above this order amount.')
    )
    max_discount_amount = models.DecimalField(
        _('max discount (₹)'), max_digits=10, decimal_places=2,
        null=True, blank=True,
        help_text=_('Cap on discount for percentage coupons.')
    )
    valid_from = models.DateTimeField(_('valid from'))
    valid_to = models.DateTimeField(_('valid until'))
    usage_limit = models.PositiveIntegerField(
        _('usage limit'), null=True, blank=True,
        help_text=_('Max number of times this coupon can be used. Leave blank for unlimited.')
    )
    times_used = models.PositiveIntegerField(_('times used'), default=0)
    is_active = models.BooleanField(_('active'), default=True)

    class Meta:
        verbose_name = _('coupon')
        verbose_name_plural = _('coupons')
        ordering = ['-valid_from']

    def __str__(self):
        if self.discount_type == self.DiscountType.PERCENTAGE:
            return f'{self.code} ({self.discount_value}% off)'
        return f'{self.code} (₹{self.discount_value} off)'

    def is_valid(self, order_total=None):
        """Check if the coupon is currently valid."""
        now = timezone.now()
        if not self.is_active:
            return False
        if now < self.valid_from or now > self.valid_to:
            return False
        if self.usage_limit and self.times_used >= self.usage_limit:
            return False
        if self.min_order_value and order_total and order_total < self.min_order_value:
            return False
        return True

    def calculate_discount(self, order_total):
        """Calculate the discount amount for a given order total."""
        if self.discount_type == self.DiscountType.PERCENTAGE:
            discount = order_total * (self.discount_value / 100)
            if self.max_discount_amount:
                discount = min(discount, self.max_discount_amount)
        else:
            discount = min(self.discount_value, order_total)
        return round(discount, 2)


class SaleLabelManager(models.Manager):
    def active(self):
        """Return sale labels that are currently active and within date range."""
        now = timezone.now()
        return self.filter(is_active=True).filter(
            models.Q(start_date__isnull=True) | models.Q(start_date__lte=now),
            models.Q(end_date__isnull=True) | models.Q(end_date__gte=now),
        ).order_by('display_order')


class SaleLabel(models.Model):
    """
    Sliding sale/offer ticker that appears just below the navigation bar.
    Multiple active labels are joined and scroll horizontally in a
    continuous marquee loop. Fully manageable from Django admin.
    """

    text = models.CharField(
        _('label text'), max_length=300,
        help_text=_('The sale/offer message shown to customers, e.g. "🔥 Flat 50% OFF on all Kids Wear!"')
    )
    link_url = models.CharField(
        _('link URL'), max_length=500, blank=True,
        help_text=_('Optional URL the label links to when clicked (e.g. /en/shop/?sale=true).')
    )
    icon = models.CharField(
        _('icon class'), max_length=50, blank=True, default='bi-tag-fill',
        help_text=_('Bootstrap icon class (e.g. bi-tag-fill, bi-gift, bi-percent). Leave blank for no icon.')
    )
    bg_color = models.CharField(
        _('background color'), max_length=20, blank=True, default='',
        help_text=_('CSS color for this label\'s background. Leave blank for default brand gradient.')
    )
    text_color = models.CharField(
        _('text color'), max_length=20, blank=True, default='#FFFFFF',
        help_text=_('CSS color for the text.')
    )
    is_active = models.BooleanField(_('active'), default=True)
    display_order = models.PositiveIntegerField(_('display order'), default=0)
    start_date = models.DateTimeField(
        _('start date'), null=True, blank=True,
        help_text=_('Label starts showing at this date. Leave blank for immediate.')
    )
    end_date = models.DateTimeField(
        _('end date'), null=True, blank=True,
        help_text=_('Label stops showing after this date. Leave blank for no end.')
    )
    created_at = models.DateTimeField(_('created'), auto_now_add=True)

    objects = SaleLabelManager()

    class Meta:
        verbose_name = _('sale label')
        verbose_name_plural = _('sale labels')
        ordering = ['display_order']

    def __str__(self):
        return self.text[:60]


class InstagramPost(models.Model):
    """
    Homepage Instagram wall / showcase post.
    Fully manageable by store admin without any third-party widgets.
    """
    title = models.CharField(
        _('title / caption'), max_length=150, blank=True,
        help_text=_('Short title or outfit caption.')
    )
    image = models.ImageField(
        _('post photo'), upload_to='instagram/',
        help_text=_('Recommended: Square JPG or WebP image (e.g., 600×600 px).')
    )
    post_url = models.URLField(
        _('Instagram URL'), blank=True,
        default='https://www.instagram.com/siddhivinayak_collection21',
        help_text=_('Direct link to this Instagram post or profile.')
    )
    likes_count = models.PositiveIntegerField(
        _('likes count'), default=0, blank=True,
        help_text=_('Simulated or actual likes count to display on hover.')
    )
    comments_count = models.PositiveIntegerField(
        _('comments count'), default=0, blank=True,
        help_text=_('Simulated or actual comments count to display on hover.')
    )
    is_active = models.BooleanField(_('active'), default=True)
    display_order = models.PositiveIntegerField(_('display order'), default=0)
    created_at = models.DateTimeField(_('created'), auto_now_add=True)

    class Meta:
        verbose_name = _('Instagram post')
        verbose_name_plural = _('Instagram posts')
        ordering = ['display_order', '-created_at']

    def __str__(self):
        return self.title or f"Instagram Post #{self.id}"


class FlashSaleManager(models.Manager):
    def current_active(self):
        """
        Return the single currently running flash sale with highest priority.
        start_time <= now <= end_time and is_active=True.
        """
        now = timezone.now()
        return self.filter(
            is_active=True,
            start_time__lte=now,
            end_time__gt=now,
        ).order_by('-priority', '-created_at').first()


class FlashSale(models.Model):
    """
    Festive Flash Sale & Countdown Timer event.
    Displays a luxury sticky urgency ticker at top of screen, homepage festive card,
    and product detail countdown strip.
    """
    class Theme(models.TextChoices):
        FESTIVE_ROSE = 'festive_rose', _('Festive Rose & Wine (Luxury Default)')
        ROYAL_GOLD = 'royal_gold', _('Royal Burgundy & Warm Gold')
        MIDNIGHT_ROSE = 'midnight_rose', _('Midnight Glamour & Metallic Pink')
        SUNSET_ORANGE = 'sunset_orange', _('Festive Saffron & Marigold Glow')

    title = models.CharField(
        _('sale title / occasion'), max_length=150,
        help_text=_('E.g. Diwali Dhamaka Special, Navratri Grand Flash Sale, Wedding Season Gala')
    )
    badge_text = models.CharField(
        _('badge text'), max_length=60, default='⚡ FLASH DEAL',
        help_text=_('E.g. ⚡ FLASH SALE, 🪔 DIWALI SPECIAL, 🔥 LIMITED OFFER')
    )
    headline = models.CharField(
        _('main offer headline'), max_length=200,
        help_text=_('E.g. Flat 30% OFF on Festive Silk Sarees & Kurtas')
    )
    subheadline = models.CharField(
        _('subheadline / conditions'), max_length=250, blank=True,
        help_text=_('E.g. Use code at checkout • Free Express Shipping on orders above ₹999')
    )
    coupon_code = models.CharField(
        _('coupon code'), max_length=30, blank=True,
        help_text=_('Optional coupon code that users can copy in 1 click (e.g. FESTIVE30)')
    )
    cta_text = models.CharField(
        _('button text'), max_length=50, default='Shop Now',
        help_text=_('CTA text, e.g. Shop Now, Explore Deals, Claim Offer')
    )
    cta_link = models.CharField(
        _('button link URL'), max_length=500, default='/shop/?sale=true',
        help_text=_('URL where the button redirects.')
    )
    theme = models.CharField(
        _('color theme'), max_length=30,
        choices=Theme.choices, default=Theme.FESTIVE_ROSE
    )
    start_time = models.DateTimeField(
        _('start date & time'),
        help_text=_('When the flash sale goes live.')
    )
    end_time = models.DateTimeField(
        _('end date & time'),
        help_text=_('When the countdown reaches zero and the sale expires.')
    )
    is_active = models.BooleanField(
        _('active'), default=True,
        help_text=_('Uncheck to temporarily disable without deleting.')
    )
    priority = models.PositiveIntegerField(
        _('priority order'), default=0,
        help_text=_('Higher priority flash sales take precedence if dates overlap.')
    )
    show_on_homepage = models.BooleanField(
        _('show festive card on homepage'), default=True,
        help_text=_('Display a dedicated luxury festive spotlight banner on homepage.')
    )
    show_on_pdp = models.BooleanField(
        _('show countdown pill on product detail pages'), default=True,
        help_text=_('Display high-urgency countdown strip above Add to Cart button on PDP.')
    )
    created_at = models.DateTimeField(_('created at'), auto_now_add=True)
    updated_at = models.DateTimeField(_('updated at'), auto_now=True)

    objects = FlashSaleManager()

    class Meta:
        verbose_name = _('festive flash sale')
        verbose_name_plural = _('festive flash sales')
        ordering = ['-priority', '-start_time']

    def __str__(self):
        return f"{self.title} ({self.get_theme_display()})"

    @property
    def is_live(self):
        now = timezone.now()
        return self.is_active and self.start_time <= now <= self.end_time

    @property
    def is_upcoming(self):
        now = timezone.now()
        return self.is_active and now < self.start_time

    @property
    def is_expired(self):
        now = timezone.now()
        return now > self.end_time

    @property
    def seconds_remaining(self):
        if not self.is_live:
            return 0
        diff = (self.end_time - timezone.now()).total_seconds()
        return max(0, int(diff))

    @property
    def end_time_iso(self):
        return self.end_time.isoformat()

    @property
    def theme_css(self):
        themes = {
            self.Theme.FESTIVE_ROSE: {
                'bg_gradient': 'linear-gradient(135deg, #7B1B38 0%, #C8426A 50%, #D86088 100%)',
                'badge_bg': '#FFF0F5',
                'badge_text': '#9B1B47',
                'pill_bg': 'rgba(255, 255, 255, 0.22)',
                'accent_color': '#FFE4EE',
                'btn_bg': '#FFFFFF',
                'btn_text': '#9B1B47',
                'border_color': 'rgba(255, 255, 255, 0.3)',
            },
            self.Theme.ROYAL_GOLD: {
                'bg_gradient': 'linear-gradient(135deg, #2E050D 0%, #61121E 50%, #9C6C1B 100%)',
                'badge_bg': '#FFF8DC',
                'badge_text': '#61121E',
                'pill_bg': 'rgba(218, 165, 32, 0.22)',
                'accent_color': '#FCE883',
                'btn_bg': '#F5D061',
                'btn_text': '#330810',
                'border_color': 'rgba(245, 208, 97, 0.4)',
            },
            self.Theme.MIDNIGHT_ROSE: {
                'bg_gradient': 'linear-gradient(135deg, #140810 0%, #280E1D 50%, #801C47 100%)',
                'badge_bg': '#FFE6F0',
                'badge_text': '#801C47',
                'pill_bg': 'rgba(255, 255, 255, 0.16)',
                'accent_color': '#FFB3D1',
                'btn_bg': '#FFFFFF',
                'btn_text': '#660C33',
                'border_color': 'rgba(200, 66, 106, 0.45)',
            },
            self.Theme.SUNSET_ORANGE: {
                'bg_gradient': 'linear-gradient(135deg, #7A132C 0%, #B83A1B 50%, #D35400 100%)',
                'badge_bg': '#FFF3E0',
                'badge_text': '#9C2710',
                'pill_bg': 'rgba(255, 255, 255, 0.22)',
                'accent_color': '#FFE0B2',
                'btn_bg': '#FFFFFF',
                'btn_text': '#9C2710',
                'border_color': 'rgba(255, 255, 255, 0.35)',
            },
        }
        return themes.get(self.theme, themes[self.Theme.FESTIVE_ROSE])


# Invalidate caches on FlashSale save/delete
from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from django.core.cache import cache

@receiver([post_save, post_delete], sender=FlashSale)
def clear_flash_sale_cache(sender, **kwargs):
    cache.delete('active_flash_sale')

@receiver([post_save, post_delete], sender=SaleLabel)
def clear_sale_label_cache(sender, **kwargs):
    cache.delete('active_sale_labels')


