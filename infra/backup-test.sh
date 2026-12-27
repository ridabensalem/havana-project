#!/bin/sh
# Destroys a database and gets it back from its backup. Measures the time and what is lost.
# Uses a system of its own with 50,000 guests, and deletes it at the end. Your data stays.
set -eu
cd "$(dirname "$0")/.."
export DEMO_MODE=0 DEMO_CLOCK=running PUBLIC_URL=http://localhost:8099 CSRF_TRUSTED_ORIGINS=http://localhost:8099
export BACKUP_EVERY=5
keys=$(mktemp -d)
system() {
  docker compose -p havana-backup-test -f docker-compose.yml -f infra/load/docker-compose.yml \
    -f infra/backup/docker-compose.yml "$@"
}
ask() { system exec -T db psql -U postgres -d "$database" -tAc "$1"; }
finish() { system down --volumes >/dev/null 2>&1; rm -rf "$keys"; }
trap finish EXIT
database=$(sed -n 's/^DB_NAME=//p' .env)

export BACKUP_PUBLIC_KEY=none
system build -q db
docker run --rm havana-db age-keygen > "$keys/key" 2>/dev/null
export BACKUP_PUBLIC_KEY=$(sed -n 's/^# public key: //p' "$keys/key") BACKUP_PRIVATE_KEY_FILE="$keys/key"
system up -d --wait db redis api web 2>/dev/null
system exec -T api python manage.py shell -v 0 < infra/load/fill.py >/dev/null
echo "Filled: $(ask 'SELECT count(*) FROM guests_guest') guests"

ask "CREATE TABLE mark (at timestamptz)" >/dev/null
begin=$(date +%s)
system run --rm --no-deps backup once
echo "PASS  a full copy took $(($(date +%s) - begin)) s and is $(system exec -T db sh -c 'du -sh /backups/base | cut -f1')"

if system run --rm --no-deps -e BACKUP_PUBLIC_KEY=wrong backup once >/dev/null 2>&1; then echo "FAIL  a broken copy counts as good"; exit 1; fi
[ "$(system exec -T db sh -c 'ls /backups/base | wc -l' | tr -d ' ')" = 1 ] && echo "PASS  a copy that fails leaves nothing behind" || { echo "FAIL  a broken copy stayed"; exit 1; }

# Someone works on, one line each second, until the computer breaks.
for _ in $(seq 25); do ask "INSERT INTO mark VALUES (clock_timestamp())" >/dev/null; sleep 1; done
before=$(ask "SELECT count(*) FROM guests_guest")
last=$(ask "SELECT extract(epoch FROM max(at))::int FROM mark")
system kill db >/dev/null 2>&1
system rm -sf db backup api web >/dev/null 2>&1
docker volume rm havana-backup-test_db-data >/dev/null
echo "The database is gone."

begin=$(date +%s)
system run --rm --no-deps restore 2>&1 | grep -E "^Restor"
system up -d --wait db api web 2>/dev/null
took=$(($(date +%s) - begin))
after=$(ask "SELECT count(*) FROM guests_guest")
found=$(ask "SELECT extract(epoch FROM max(at))::int FROM mark")
[ "$before" = "$after" ] && echo "PASS  all $after guests are back" || { echo "FAIL  $before guests before, $after now"; exit 1; }
echo "PASS  from nothing to a working system in $took s"
lost=$((last - found))
[ "$lost" -le $((BACKUP_EVERY + 5)) ] && echo "PASS  the last $lost s are lost (a piece is saved every $BACKUP_EVERY s here, 600 s by default)" \
  || { echo "FAIL  $lost s are lost"; exit 1; }
[ "$(curl -s "$PUBLIC_URL/api/v1/health")" = '{"status":"ok","database":"ok","redis":"ok"}' ] && echo "PASS  it answers"
if system exec -T db sh -c 'zstd -dc /backups/base/*.age' >/dev/null 2>&1; then echo "FAIL  the backup is readable"; exit 1; fi
echo "PASS  nobody can read the backup without the key"
