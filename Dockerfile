# ─── Siddhivinayak Collection — Dockerfile ───────────────────────────────────
# Python 3.12 slim image
FROM python:3.12-slim

# Environment
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# System dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Working directory
WORKDIR /app

# Install Python dependencies first (Docker cache layer optimization)
COPY requirements.txt /app/
RUN pip install --upgrade pip && pip install -r requirements.txt

# Copy project files
COPY . /app/

# Set working directory to where manage.py lives
WORKDIR /app/app

# Expose port (Railway injects PORT env var at runtime)
EXPOSE ${PORT:-8000}

# Default: migrate + collectstatic + start gunicorn
# Uses PORT env var from Railway (defaults to 8000 for local Docker)
CMD bash -c "\
    python manage.py migrate --noinput && \
    python manage.py collectstatic --noinput && \
    exec gunicorn siddhivinayak.wsgi:application \
        --bind 0.0.0.0:${PORT:-8000} \
        --workers 2 \
        --timeout 120 \
        --access-logfile - \
        --error-logfile -"
