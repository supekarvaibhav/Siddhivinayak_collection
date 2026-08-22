"""
WSGI config for Siddhivinayak Collection project.
"""
import os
from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'siddhivinayak.settings')
application = get_wsgi_application()
