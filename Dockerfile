# ─── Siddhivinayak Collection — Dockerfile ───────────────────────────────────
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# System dependencies + Node.js 20 (needed to build Tailwind CSS at build time)
RUN apt-get update && apt-get install -y \
    build-essential \
    libpq-dev \
    curl \
    && curl -fsSL https://deb.nodesource.com/setup_20.x | bash - \
    && apt-get install -y nodejs \
    && rm -rf /var/lib/apt/lists/*

# Working directory
WORKDIR /app

# Install Python dependencies
COPY requirements.txt /app/
RUN pip install --upgrade pip && pip install -r requirements.txt

# Copy project files
COPY . /app/

# ── Build Tailwind CSS ───────────────────────────────────────────────────────
# Compiles Tailwind + DaisyUI into a single minified CSS file at build time.
# Node.js is only needed here — it is NOT used at runtime.
RUN npm install --prefix /app && npm run build:css --prefix /app
# ─────────────────────────────────────────────────────────────────────────────

# Fix Windows CRLF line endings on entrypoint and make executable
RUN sed -i 's/\r$//' /app/entrypoint.sh && chmod +x /app/entrypoint.sh

# Set working directory to where manage.py lives
WORKDIR /app/app

EXPOSE 8000

# entrypoint.sh runs migrations + collectstatic, then gunicorn
CMD ["/app/entrypoint.sh"]
