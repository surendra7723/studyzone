#!/bin/bash
set -e

wait_for_db() {
    echo "Waiting for database connection..."
    for attempt in {1..30}; do
        if python -c 'from django.db import connection; connection.ensure_connection()' >/dev/null 2>&1; then
            echo "Database is ready."
            return 0
        fi
        echo "Database not ready (attempt $attempt/30); retrying..."
        sleep 2
    done
    echo "ERROR: Database connection failed after 30 attempts." >&2
    return 1
}

wait_for_redis() {
    echo "Waiting for Redis connection..."
    for attempt in {1..30}; do
        if python -c 'import os, redis; redis.Redis.from_url(os.environ["CELERY_BROKER_URL"], socket_connect_timeout=2).ping()' >/dev/null 2>&1; then
            echo "Redis is ready."
            return 0
        fi
        echo "Redis not ready (attempt $attempt/30); retrying..."
        sleep 2
    done
    echo "ERROR: Redis connection failed after 30 attempts." >&2
    return 1
}

wait_for_db
wait_for_redis

if [[ "${RUN_MIGRATIONS:-false}" == "true" ]]; then
    echo "Running database migrations..."
    python manage.py migrate --noinput

    if [[ "${RUN_COLLECTSTATIC:-false}" == "true" ]]; then
        echo "Collecting static files..."
        python manage.py collectstatic --noinput
    fi

    if [[ -n "${DJANGO_SUPERUSER_EMAIL:-}" && -n "${DJANGO_SUPERUSER_PASSWORD:-}" ]]; then
        echo "Creating superuser if not exists..."
        python manage.py shell -c '
import os
from django.contrib.auth import get_user_model

User = get_user_model()
email = os.environ["DJANGO_SUPERUSER_EMAIL"]
if not User.objects.filter(email=email).exists():
    User.objects.create_superuser(
        username=os.getenv("DJANGO_SUPERUSER_USERNAME", email),
        email=email,
        password=os.environ["DJANGO_SUPERUSER_PASSWORD"],
    )
'
    fi
fi

echo "Starting application: $*"
exec "$@"
