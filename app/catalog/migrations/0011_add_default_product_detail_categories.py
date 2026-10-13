from django.db import migrations

def create_default_categories(apps, schema_editor):
    ProductDetailCategory = apps.get_model('catalog', 'ProductDetailCategory')
    defaults = [
        ('General Details', 0),
        ('Fabric & Care', 1),
        ('Style & Fit', 2),
        ('Manufacturing & Origin', 3),
    ]
    for name, order in defaults:
        ProductDetailCategory.objects.get_or_create(
            name=name,
            defaults={'display_order': order}
        )

def remove_default_categories(apps, schema_editor):
    ProductDetailCategory = apps.get_model('catalog', 'ProductDetailCategory')
    ProductDetailCategory.objects.filter(
        name__in=['General Details', 'Fabric & Care', 'Style & Fit', 'Manufacturing & Origin']
    ).delete()

class Migration(migrations.Migration):

    dependencies = [
        ('catalog', '0010_productdetailcategory_productspecification'),
    ]

    operations = [
        migrations.RunPython(create_default_categories, remove_default_categories),
    ]
