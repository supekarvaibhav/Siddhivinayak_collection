"""Gunicorn configuration for Railway deployment.

Reads PORT from environment variable (set by Railway at runtime).
No shell expansion needed — Python reads it directly.
"""
import os

# Railway injects PORT env var; default to 8000 for local development
bind = f"0.0.0.0:{os.environ.get('PORT', '8000')}"
workers = 2
timeout = 120
accesslog = "-"
errorlog = "-"
