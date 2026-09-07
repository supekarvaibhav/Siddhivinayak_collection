# Use official Python runtime as a parent image
FROM python:3.12-slim

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE 1
ENV PYTHONUNBUFFERED 1

# Set work directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt /app/
RUN pip install --upgrade pip && pip install -r requirements.txt

# Copy project files
COPY . /app/

# Set working directory to where manage.py is
WORKDIR /app/app

# Expose port
EXPOSE 8000

# Make entrypoint executable
RUN chmod +x /app/app/entrypoint.sh

# Run entrypoint.sh
ENTRYPOINT ["/app/app/entrypoint.sh"]
