import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'siddhivinayak.settings')
django.setup()

from catalog.models import Category

def create_categories():
    # Root categories
    mens, _ = Category.objects.get_or_create(slug='mens', defaults={'name': 'Mens'})
    womens, _ = Category.objects.get_or_create(slug='womens', defaults={'name': 'Womens'})
    kids, _ = Category.objects.get_or_create(slug='kids', defaults={'name': 'Kids'})
    
    # Standard Subcategories
    mens_subs = ['Shirts', 'T-Shirts', 'Jeans', 'Trousers', 'Kurtas', 'Activewear']
    womens_subs = ['Tops', 'Dresses', 'Kurtis', 'Sarees', 'Jeans', 'Activewear']
    kids_subs = ['Boys Clothing', 'Girls Clothing', 'Infants']
    
    for name in mens_subs:
        slug = f'mens-{name.lower().replace(" ", "-")}'
        Category.objects.get_or_create(slug=slug, defaults={'name': name, 'parent': mens})
        
    for name in womens_subs:
        slug = f'womens-{name.lower().replace(" ", "-")}'
        Category.objects.get_or_create(slug=slug, defaults={'name': name, 'parent': womens})
        
    for name in kids_subs:
        slug = f'kids-{name.lower().replace(" ", "-")}'
        Category.objects.get_or_create(slug=slug, defaults={'name': name, 'parent': kids})

    print("Successfully seeded standard subcategories!")

if __name__ == '__main__':
    create_categories()
