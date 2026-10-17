"""
Add is_returnable and is_exchangeable fields to Product model.
Both default to True so existing products are returnable and exchangeable.
"""
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('catalog', '0012_productreview'),
    ]

    operations = [
        migrations.AddField(
            model_name='product',
            name='is_returnable',
            field=models.BooleanField(
                default=True,
                help_text='Allow 7-day returns for this product. Uncheck for final-sale / custom items.',
                verbose_name='returnable',
            ),
        ),
        migrations.AddField(
            model_name='product',
            name='is_exchangeable',
            field=models.BooleanField(
                default=True,
                help_text='Allow size/color exchange for this product. Uncheck for custom-stitched items.',
                verbose_name='exchangeable',
            ),
        ),
    ]
