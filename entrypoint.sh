#!/bin/bash

set -e

# Load environment variables from .env file if it exists
if [ -f /app/.env ]; then
    echo "📋 Loading environment variables from .env file..."
    set -a
    source /app/.env
    set +a
fi

echo "🚀 Starting Fursa Backend..."

# Wait for PostgreSQL to be ready
echo "⏳ Waiting for PostgreSQL..."
DB_HOST=${DB_HOST}
DB_PORT=${DB_PORT}
while ! nc -z "$DB_HOST" "$DB_PORT" 2>/dev/null; do
  sleep 0.1
done
echo "✅ PostgreSQL is ready"

# Wait for Redis to be ready
echo "⏳ Waiting for Redis..."
REDIS_HOST=$(echo "${CELERY_BROKER_URL}" | sed -e 's/redis:\/\///' -e 's/:.*$//')
REDIS_PORT=$(echo "${CELERY_BROKER_URL}" | sed -e 's/.*://' -e 's/\/.*$//')
while ! nc -z "$REDIS_HOST" "${REDIS_PORT}" 2>/dev/null; do
  sleep 0.1
done
echo "✅ Redis is ready"

# Create log and static directories and fix permissions
echo "📁 Fixing permissions for volumes and logs..."
mkdir -p /app/logs /app/staticfiles /app/media /var/log/supervisor /var/run/supervisor
chown -R fursa:fursa /app/staticfiles /app/media /app/logs /var/log/supervisor /var/run/supervisor
chmod -R 755 /app/staticfiles /app/media /app/logs

# Run database migrations
echo "📦 Running database migrations..."
python manage.py migrate --noinput

# Collect static files
echo "📦 Collecting static files..."
python manage.py collectstatic --noinput --clear

if [ "$#" -eq 0 ]; then
    echo "🎯 Starting services with Supervisor (Default)..."
    # Supervisor will manage dropping privileges for gunicorn via supervisor.conf
    exec /usr/bin/supervisord -n -c /etc/supervisor/supervisord.conf
else
    echo "🎯 Running custom command as fursa: $@"
    exec gosu fursa "$@"
fi