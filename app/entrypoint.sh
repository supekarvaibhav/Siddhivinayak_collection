#!/bin/bash
set -e

echo "Waiting for postgres..."
# A proper wait-for-it script is recommended for production, 
# but for now we sleep briefly to let the DB start.
sleep 3 

echo "Applying database migrations..."
python manage.py migrate

echo "Collecting static files..."
python manage.py collectstatic --noinput

echo "Starting Gunicorn server..."
exec gunicorn siddhivinayak.wsgi:application --bind 0.0.0.0:8000 --workers 3
