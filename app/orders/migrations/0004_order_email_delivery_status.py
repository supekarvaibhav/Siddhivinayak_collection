# Generated manually for order confirmation email delivery status tracking
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('orders', '0003_order_confirmation_email_sent'),
    ]

    operations = [
        migrations.AddField(
            model_name='order',
            name='email_delivery_status',
            field=models.CharField(
                blank=True,
                default='',
                help_text='Latest delivery status or error details for order notification.',
                max_length=255,
                verbose_name='email delivery status',
            ),
        ),
    ]
