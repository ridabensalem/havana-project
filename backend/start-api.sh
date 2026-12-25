#!/bin/sh
# Migrate as the owner, then forget the owner's password before serving requests.
set -eu
DATABASE_ROLE=owner python manage.py migrate --noinput
unset DB_OWNER_USER DB_OWNER_PASSWORD
if [ "${DEMO_MODE:-0}" = 1 ]; then python manage.py seed_demo; fi
exec uvicorn config.asgi:application --host 0.0.0.0 --port 8000 --lifespan off --no-access-log "$@"
