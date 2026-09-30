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

# Make entrypoint executable and fix Windows CRLF line endings
RUN sed -i 's/\r$//' /app/entrypoint.sh && chmod +x /app/entrypoint.sh

# Set working directory to where manage.py lives
WORKDIR /app/app

# Expose port
EXPOSE 8000

# Use ENTRYPOINT so Railway cannot override the start command.
# gunicorn.conf.py reads PORT from os.environ (set by Railway at runtime).
ENTRYPOINT ["/app/entrypoint.sh"]
