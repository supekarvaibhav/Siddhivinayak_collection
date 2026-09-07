"""
ASGI config for Siddhivinayak Collection project.
"""
import os
from django.core.asgi import get_asgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'siddhivinayak.settings')
application = get_asgi_application()
