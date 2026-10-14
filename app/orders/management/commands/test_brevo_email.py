"""
Management command to test Brevo SMTP connectivity and email delivery.
Usage:
    python manage.py test_brevo_email [recipient_email]
"""
from django.core.management.base import BaseCommand
from django.core.mail import send_mail, get_connection
from django.conf import settings
from email.utils import formataddr


class Command(BaseCommand):
    help = 'Test Brevo / Sendinblue SMTP email dispatch'

    def add_arguments(self, parser):
        parser.add_argument(
            'recipient',
            nargs='?',
            default='svcollection23@gmail.com',
            help='Recipient email address to test delivery (defaults to svcollection23@gmail.com)'
        )
        parser.add_argument(
            '--order',
            dest='order_num',
            default=None,
            help='Test sending actual order confirmation email for a specific order number or ID'
        )

    def handle(self, *args, **options):
        recipient = options['recipient']
        order_num = options.get('order_num')
        self.stdout.write(self.style.NOTICE("═══════════════════════════════════════════════════════════"))
        self.stdout.write(self.style.NOTICE("  Siddhivinayak Collection — Brevo SMTP Diagnostic Tool"))
        self.stdout.write(self.style.NOTICE("═══════════════════════════════════════════════════════════"))

        self.stdout.write(f"EMAIL_BACKEND       : {getattr(settings, 'EMAIL_BACKEND', 'Not set')}")
        self.stdout.write(f"EMAIL_HOST          : {getattr(settings, 'EMAIL_HOST', 'Not set')}")
        self.stdout.write(f"EMAIL_PORT          : {getattr(settings, 'EMAIL_PORT', 'Not set')}")
        self.stdout.write(f"EMAIL_USE_TLS       : {getattr(settings, 'EMAIL_USE_TLS', 'Not set')}")
        self.stdout.write(f"EMAIL_USE_SSL       : {getattr(settings, 'EMAIL_USE_SSL', 'Not set')}")
        self.stdout.write(f"EMAIL_TIMEOUT       : {getattr(settings, 'EMAIL_TIMEOUT', 'Not set')}s")
        self.stdout.write(f"EMAIL_HOST_USER     : {getattr(settings, 'EMAIL_HOST_USER', '') or '(Empty)'}")
        has_password = bool(getattr(settings, 'EMAIL_HOST_PASSWORD', ''))
        self.stdout.write(f"EMAIL_HOST_PASSWORD : {'✓ Configured (hidden)' if has_password else '✗ MISSING'}")
        self.stdout.write(f"DEFAULT_FROM_EMAIL  : {getattr(settings, 'DEFAULT_FROM_EMAIL', 'Not set')}")
        self.stdout.write(f"ADMIN_EMAIL         : {getattr(settings, 'ADMIN_EMAIL', 'Not set')}")
        self.stdout.write("───────────────────────────────────────────────────────────")

        if not has_password or not getattr(settings, 'EMAIL_HOST_USER', ''):
            self.stdout.write(self.style.ERROR(
                "ERROR: BREVO_SMTP_LOGIN or BREVO_SMTP_PASSWORD missing in environment!\n"
                "Please configure BREVO_SMTP_LOGIN and BREVO_SMTP_PASSWORD in Railway variables."
            ))
            return

        if order_num:
            self.stdout.write(f"Testing order confirmation email dispatch for: {order_num}...")
            from orders.models import Order
            from orders.emails import send_order_confirmation_email

            order = None
            if order_num.isdigit():
                order = Order.objects.filter(id=int(order_num)).first()
            if not order:
                clean_num = order_num.lstrip('#').strip()
                order = Order.objects.filter(order_number__icontains=clean_num).first()

            if not order:
                self.stdout.write(self.style.ERROR(f"Order '{order_num}' not found in database!"))
                return

            self.stdout.write(f"Found Order: #{order.order_number} (ID: {order.id})")
            self.stdout.write(f"Customer Name  : {order.full_name}")
            self.stdout.write(f"Order Email    : {order.email or '(None)'}")
            self.stdout.write(f"User Email     : {getattr(order.user, 'email', '') or '(None)'}")
            self.stdout.write(f"Customer Email : {order.customer_email or '(EMPTY!)'}")
            self.stdout.write(f"Status         : {order.get_status_display()}")
            self.stdout.write(f"Email Sent Flag: {order.confirmation_email_sent}")
            self.stdout.write(f"Delivery Status: {order.email_delivery_status or '(None)'}")

            if not order.customer_email:
                self.stdout.write(self.style.ERROR(
                    f"\nCANNOT SEND: Order has NO recipient email address!\n"
                    f"Please edit this order in Django admin and enter customer's email."
                ))
                return

            self.stdout.write(f"\nDispatching confirmation email to {order.customer_email}...")
            success, msg = send_order_confirmation_email(order, force_resend=True)
            if success:
                self.stdout.write(self.style.SUCCESS(f"✓ {msg}"))
            else:
                self.stdout.write(self.style.ERROR(f"✗ {msg}"))
            return

        self.stdout.write("Testing SMTP connection to Brevo...")
        try:
            connection = get_connection(fail_silently=False)
            connection.open()
            self.stdout.write(self.style.SUCCESS("✓ SMTP handshake & TLS connection established successfully!"))
            connection.close()
        except Exception as conn_err:
            self.stdout.write(self.style.ERROR(f"✗ SMTP Connection failed: {conn_err}"))
            self.stdout.write(self.style.WARNING(
                "\nPossible causes:\n"
                "1. Incorrect BREVO_SMTP_LOGIN or BREVO_SMTP_PASSWORD\n"
                "2. Port blocked or TLS mismatch\n"
                "3. Brevo account suspended or unverified"
            ))
            return

        self.stdout.write(f"Sending test email to {recipient}...")
        raw_from = getattr(settings, 'DEFAULT_FROM_EMAIL', 'svcollection23@gmail.com')
        from_email = formataddr(('Siddhivinayak Collection', raw_from)) if '<' not in raw_from else raw_from

        subject = "Test Email — Siddhivinayak Collection Email Setup Verified"
        body = (
            f"Hello,\n\n"
            f"This is a confirmation test email from Siddhivinayak Collection!\n\n"
            f"If you are reading this, your Brevo SMTP relay integration is 100% working.\n"
            f"Your e-commerce platform is ready to send automatic order confirmations, receipts, and customer notifications.\n\n"
            f"Configured sender: {from_email}\n"
            f"Host: {settings.EMAIL_HOST}:{settings.EMAIL_PORT}\n\n"
            f"Har Har Mahadev & Jai Siddhivinayak!"
        )

        try:
            send_mail(
                subject=subject,
                message=body,
                from_email=from_email,
                recipient_list=[recipient],
                fail_silently=False,
            )
            self.stdout.write(self.style.SUCCESS(f"✓ Test email successfully dispatched to {recipient}!"))
            self.stdout.write(self.style.SUCCESS("Check your inbox / spam folder for the test message."))
        except Exception as send_err:
            self.stdout.write(self.style.ERROR(f"✗ Failed to send email: {send_err}"))
            self.stdout.write(self.style.WARNING(
                "\nCommon Brevo SMTP error causes:\n"
                "- 550 5.7.1 Sender address not allowed: Brevo only allows sending from your registered account email (svcollection23@gmail.com).\n"
                "- Check that DEFAULT_FROM_EMAIL matches your Brevo verified sender."
            ))
