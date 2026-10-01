"""
One-time script: re-uploads all product images stored as local file paths to Cloudinary.
Run via manage.py shell:
    E:\anconda\python.exe app/manage.py shell < scripts/reupload_images_to_cloudinary.py
"""
import os
from django.core.files import File
from catalog.models import ProductImage

BASE_MEDIA = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'app', 'media')

images = ProductImage.objects.all()
print(f"Found {images.count()} product images in DB.")

for img in images:
    name = img.image.name
    local_path = os.path.join(BASE_MEDIA, name)

    if os.path.exists(local_path):
        print(f"[UPLOAD] ID={img.id} product='{img.product.name}' -> {local_path}")
        with open(local_path, 'rb') as f:
            img.image.save(os.path.basename(local_path), File(f), save=True)
        print(f"  -> Cloudinary URL: {img.image.url}")
    else:
        print(f"[SKIP]   ID={img.id} product='{img.product.name}' -> LOCAL FILE NOT FOUND: {local_path}")

print("Done!")
