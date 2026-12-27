#!/bin/sh
# Measures the speed targets with 20 shelters, 1,000 beds, 50,000 guests and 200 people.
# Starts a system of its own on port 8099 and deletes it at the end. Your data stays.
# `keep` leaves it running, for another look. `end` deletes it.
set -eu
cd "$(dirname "$0")/.."
export DEMO_MODE=0 DEMO_CLOCK=running PUBLIC_URL=http://localhost:8099 CSRF_TRUSTED_ORIGINS=http://localhost:8099
system() { docker compose -p havana-load -f docker-compose.yml -f infra/load/docker-compose.yml "$@"; }
if [ "${1:-}" = end ]; then system down --volumes; exit; fi

people=$(mktemp)
trap 'rm -f "$people"' EXIT
if [ -z "$(system ps -q web)" ]; then
  system up -d --build --wait
  system exec -T api python manage.py shell -v 0 < infra/load/fill.py | sed -n 's/^FILLED //p' > "$people"
  system exec -T db sh -c 'psql -q -U postgres -d "$DB_NAME" -c "VACUUM ANALYZE"'
  cp "$people" infra/load/people.json
fi
node infra/load/run.mjs infra/load/people.json "${SECONDS_TO_RUN:-50}"
if [ "${1:-}" != keep ]; then system down --volumes; rm -f infra/load/people.json; fi
