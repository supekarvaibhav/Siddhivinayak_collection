#!/bin/sh
set -e

echo Running database migrations...
python manage.py migrate --noinput

echo Collecting static files...
python manage.py collectstatic --noinput

echo Startup complete. Handing off to gunicorn...
exec gunicorn siddhivinayak.wsgi:application -c /app/gunicorn.conf.py
