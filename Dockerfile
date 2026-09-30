# ─── Siddhivinayak Collection — Dockerfile ───────────────────────────────────
FROM python:3.12-slim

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

# Install Python dependencies
COPY requirements.txt /app/
RUN pip install --upgrade pip && pip install -r requirements.txt

# Copy project files
COPY . /app/

# Fix Windows CRLF line endings on entrypoint and make executable
RUN sed -i 's/\r$//' /app/entrypoint.sh && chmod +x /app/entrypoint.sh

# Set working directory to where manage.py lives
WORKDIR /app/app

EXPOSE 8000

# entrypoint.sh runs migrations + collectstatic, then gunicorn
CMD ["/app/entrypoint.sh"]
