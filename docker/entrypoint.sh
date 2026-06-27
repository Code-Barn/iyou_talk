#!/bin/sh
set -e

echo "→ running database migrations"
python manage.py migrate --noinput

echo "→ collecting static files"
python manage.py collectstatic --noinput --clear

echo "→ starting server"
exec "$@"
