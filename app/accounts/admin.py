from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.translation import gettext_lazy as _
from .models import User, Address, Wishlist


class AddressInline(admin.StackedInline):
    model = Address
    extra = 0
    fields = (
        'full_name', 'phone',
        ('address_line_1', 'address_line_2'),
        ('city', 'state', 'pincode'),
        'is_default',
    )


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    """Custom user admin with phone and language fields."""

    list_display = (
        'username', 'email', 'first_name', 'last_name',
        'phone', 'preferred_language', 'is_active',
    )
    list_filter = BaseUserAdmin.list_filter + ('preferred_language',)
    search_fields = ('username', 'email', 'first_name', 'last_name', 'phone')

    fieldsets = BaseUserAdmin.fieldsets + (
        (_('Additional Info'), {
            'fields': ('phone', 'preferred_language'),
        }),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        (_('Additional Info'), {
            'fields': ('phone', 'preferred_language'),
        }),
    )
    inlines = [AddressInline]


@admin.register(Address)
class AddressAdmin(admin.ModelAdmin):
    list_display = ('full_name', 'user', 'city', 'state', 'pincode', 'is_default')
    list_filter = ('state', 'is_default')
    search_fields = ('full_name', 'city', 'pincode', 'user__username')


@admin.register(Wishlist)
class WishlistAdmin(admin.ModelAdmin):
    list_display = ('user', 'product', 'added_at')
    list_filter = ('added_at',)
    search_fields = ('user__username', 'product__name')
    raw_id_fields = ('user', 'product')
