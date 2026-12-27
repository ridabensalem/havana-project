#!/bin/sh
# Open live streams would delay a restart for minutes, so they get 3 seconds to end.
# Migrate as the owner, then forget the owner's password before serving requests.
set -eu
DATABASE_ROLE=owner python manage.py migrate --noinput
unset DB_OWNER_USER DB_OWNER_PASSWORD
if [ "${DEMO_MODE:-0}" = 1 ]; then python manage.py seed_demo; fi
# "--reload" is for development and works with one process only.
case " $* " in *" --reload "*) ;; *) set -- --workers "${WEB_PROCESSES:-1}" "$@" ;; esac
exec uvicorn config.asgi:application --host 0.0.0.0 --port 8000 --lifespan off --no-access-log --timeout-graceful-shutdown 3 "$@"
