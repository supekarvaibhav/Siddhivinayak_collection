# Generated manually for order confirmation email tracking
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('orders', '0002_add_indexes'),
    ]

    operations = [
        migrations.AddField(
            model_name='order',
            name='confirmation_email_sent',
            field=models.BooleanField(default=False, verbose_name='confirmation email sent'),
        ),
    ]
