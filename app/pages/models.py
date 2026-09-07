from django.db import models
from django.utils.translation import gettext_lazy as _

class AboutPageImage(models.Model):
    title = models.CharField(_("Title/Caption"), max_length=100, blank=True)
    image = models.ImageField(_("Image"), upload_to='about_images/')
    display_order = models.IntegerField(_("Display Order"), default=0)
    is_active = models.BooleanField(_("Active"), default=True)

    class Meta:
        ordering = ['display_order']
        verbose_name = _("About Page Image")
        verbose_name_plural = _("About Page Images")

    def __str__(self):
        return self.title or f"About Image {self.id}"
