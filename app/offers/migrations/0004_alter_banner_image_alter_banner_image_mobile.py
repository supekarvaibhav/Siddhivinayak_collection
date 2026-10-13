# Generated for banner image recommendations update
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('offers', '0003_instagrampost'),
    ]

    operations = [
        migrations.AlterField(
            model_name='banner',
            name='image',
            field=models.ImageField(
                help_text='Recommended: 1920×900 px, JPG or WebP.',
                upload_to='banners/',
                verbose_name='banner image',
            ),
        ),
        migrations.AlterField(
            model_name='banner',
            name='image_mobile',
            field=models.ImageField(
                blank=True,
                help_text='Optional mobile-optimized image. 800×800 px.',
                upload_to='banners/mobile/',
                verbose_name='mobile banner',
            ),
        ),
    ]
