#!/bin/sh
# Puts the newest copy, and everything after it, into an EMPTY database folder.
set -eu -o pipefail
data=${PGDATA:-/var/lib/postgresql/data}
if [ -n "$(ls -A "$data")" ]; then echo "The database folder is not empty. Nothing changed."; exit 1; fi
newest=$(ls /backups/base/*.age | sort | tail -1)
echo "Restoring $newest"
age -d -i /key "$newest" | zstd -q -d | tar -x -C "$data"
chmod 700 "$data"
touch "$data/recovery.signal"
# Reads the log until its end, then opens the database.
exec postgres -D "$data" -c listen_addresses= -c max_connections=300 -c archive_mode=off \
  -c "restore_command=age -d -i /key /backups/wal/%f.age | zstd -q -d -o %p" &
until [ "$(psql -h /var/run/postgresql -U postgres -tAc 'SELECT pg_is_in_recovery()' 2>/dev/null)" = f ]; do sleep 1; done
pg_ctl -D "$data" stop -m fast
echo "Restored."
