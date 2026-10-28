import os

# PORT env var: Railway injects its own port; DigitalOcean always uses 8000 behind Nginx.
# Using os.environ.get keeps this file safe to deploy on BOTH platforms simultaneously
# so Railway doesn't break while we finish migrating.
_port = os.environ.get("PORT") or "8000"
bind = "0.0.0.0:{}".format(_port)

# 2 workers: optimal for 1 GB RAM (DO) and 500 MB RAM (Railway).
# Each Django worker takes ~100-150 MB. 2 workers = ~300 MB, well within both limits.
workers = 2

# Sync workers: reliable, memory-efficient, and correct for standard Django (no async views).
worker_class = "sync"

# Kill a worker if it takes longer than 120 seconds (prevents hung payment requests etc.)
timeout = 120

# Log to stdout so Docker / Railway captures the logs.
accesslog = "-"
errorlog = "-"

# Gracefully recycle workers every 1000 requests to prevent slow memory leaks.
max_requests = 1000
max_requests_jitter = 100
