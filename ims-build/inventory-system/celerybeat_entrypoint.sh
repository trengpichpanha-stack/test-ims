#!/bin/sh
set -e

echo "→ Waiting for database..."
python manage.py wait_for_db

echo "→ Starting Celery beat..."
exec celery -A config beat -l info --scheduler django_celery_beat.schedulers:DatabaseScheduler
