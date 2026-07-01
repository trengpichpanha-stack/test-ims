#!/bin/sh
set -e

echo "→ Waiting for database..."
python manage.py wait_for_db

echo "→ Starting Celery worker..."
exec celery -A config worker -l info -Q default,reports,notifications
