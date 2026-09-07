from django.core.management.base import BaseCommand
import os
from django.conf import settings
from catalog.models import Category, Product, ProductImage

class Command(BaseCommand):
    help = 'Load dummy products from images in the media/products/images directory'

    def handle(self, *args, **kwargs):
        images_dir = os.path.join(settings.MEDIA_ROOT, 'products', 'images')
        
        if not os.path.exists(images_dir):
            self.stdout.write(self.style.ERROR(f"Directory {images_dir} does not exist."))
            return

        image_files = [f for f in os.listdir(images_dir) if os.path.isfile(os.path.join(images_dir, f))]
        
        if not image_files:
            self.stdout.write(self.style.WARNING("No images found in the directory."))
            return

        category, created = Category.objects.get_or_create(
            name="New Arrivals",
            defaults={'description': "Latest arrivals from Siddhivinayak Collection"}
        )
        if created:
            self.stdout.write(self.style.SUCCESS("Created category 'New Arrivals'"))

        for idx, filename in enumerate(image_files, start=1):
            product_name = f"Sample Product {idx}"
            
            # Check if product with this slug already exists to avoid duplicate errors
            from django.utils.text import slugify
            slug = slugify(product_name)
            if Product.objects.filter(slug=slug).exists():
                self.stdout.write(self.style.WARNING(f"Product '{product_name}' already exists. Skipping..."))
                continue

            product = Product.objects.create(
                name=product_name,
                description=f"This is a dummy description for {product_name}.",
                category=category,
                base_price=999.00,
                is_active=True,
                is_featured=True,
                is_new_arrival=True
            )

            ProductImage.objects.create(
                product=product,
                image=f"products/images/{filename}",
                alt_text=f"Image for {product_name}",
                is_primary=True,
                display_order=1
            )
            
            self.stdout.write(self.style.SUCCESS(f"Created product '{product_name}' with image '{filename}'"))
        
        self.stdout.write(self.style.SUCCESS("Successfully loaded dummy products!"))
