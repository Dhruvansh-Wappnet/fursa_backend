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

# Run database migrations
echo "📦 Running database migrations..."
python manage.py migrate --noinput

# Collect static files
echo "📦 Collecting static files..."
python manage.py collectstatic --noinput --clear

# Create log directories if they don't exist
echo "📁 Creating log directories..."
mkdir -p /app/logs /var/log/supervisor

if [ "$#" -eq 0 ]; then
    echo "🎯 Starting services with Supervisor (Default)..."
    exec /usr/bin/supervisord -n -c /etc/supervisor/supervisord.conf
else
    echo "🎯 Running custom command: $@"
    exec "$@"
fi