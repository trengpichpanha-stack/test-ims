#!/bin/sh
set -e

echo "→ Waiting for database..."
python manage.py wait_for_db

echo "→ Running migrations..."
python manage.py migrate --no-input

echo "→ Collecting static files..."
python manage.py collectstatic --no-input

echo "→ Seeding demo data (skipped if already exists)..."
python manage.py create_demo_data

echo "→ Starting Gunicorn..."
exec gunicorn config.wsgi:application \
    --bind 0.0.0.0:8000 \
    --workers 4 \
    --timeout 120 \
    --log-level info
