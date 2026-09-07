from django.contrib import admin
from .models import AboutPageImage

@admin.register(AboutPageImage)
class AboutPageImageAdmin(admin.ModelAdmin):
    list_display = ('id', 'title', 'display_order', 'is_active')
    list_editable = ('display_order', 'is_active')
