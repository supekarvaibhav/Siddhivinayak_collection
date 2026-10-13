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

    def handle(self, *args, **options):
        recipient = options['recipient']
        self.stdout.write(self.style.NOTICE("═══════════════════════════════════════════════════════════"))
        self.stdout.write(self.style.NOTICE("  Siddhivinayak Collection — Brevo SMTP Diagnostic Tool"))
        self.stdout.write(self.style.NOTICE("═══════════════════════════════════════════════════════════"))

        self.stdout.write(f"EMAIL_BACKEND       : {getattr(settings, 'EMAIL_BACKEND', 'Not set')}")
        self.stdout.write(f"EMAIL_HOST          : {getattr(settings, 'EMAIL_HOST', 'Not set')}")
        self.stdout.write(f"EMAIL_PORT          : {getattr(settings, 'EMAIL_PORT', 'Not set')}")
        self.stdout.write(f"EMAIL_USE_TLS       : {getattr(settings, 'EMAIL_USE_TLS', 'Not set')}")
        self.stdout.write(f"EMAIL_TIMEOUT       : {getattr(settings, 'EMAIL_TIMEOUT', 'Not set')}s")
        self.stdout.write(f"EMAIL_HOST_USER     : {getattr(settings, 'EMAIL_HOST_USER', '') or '(Empty)'}")
        has_password = bool(getattr(settings, 'EMAIL_HOST_PASSWORD', ''))
        self.stdout.write(f"EMAIL_HOST_PASSWORD : {'✓ Configured (hidden)' if has_password else '✗ MISSING'}")
        self.stdout.write(f"DEFAULT_FROM_EMAIL  : {getattr(settings, 'DEFAULT_FROM_EMAIL', 'Not set')}")
        self.stdout.write(f"Target Recipient    : {recipient}")
        self.stdout.write("───────────────────────────────────────────────────────────")

        if not has_password:
            self.stdout.write(self.style.ERROR(
                "ERROR: BREVO_SMTP_PASSWORD is missing in your environment variables!\n"
                "Please configure BREVO_SMTP_PASSWORD in Railway / .env."
            ))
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
                "2. Network firewall blocking port 587\n"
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
