#!/bin/sh
# A full copy each day, and nothing older than two weeks. `once` makes one copy and ends.
set -eu -o pipefail
KEEP_DAYS=14
copy() {
  mkdir -p /backups/base
  name=/backups/base/$(date -u +%Y%m%dT%H%M%SZ).tar.zst.age
  # Waits for its own log pieces, so the copy is complete by itself.
  if ! pg_basebackup -h /var/run/postgresql -U postgres -D - -F tar -X fetch -c fast \
    | zstd -q | age -r "$BACKUP_PUBLIC_KEY" > "$name.part"; then
    rm -f "$name.part"; echo "The backup failed."; return 1
  fi
  sync "$name.part" && mv "$name.part" "$name" || return 1
  echo "Copied to $name"
  find /backups/base -name '*.age' -mtime +$KEEP_DAYS -delete
  find /backups/wal -mtime +$((KEEP_DAYS + 1)) -type f -delete 2>/dev/null || true
}
if [ "${1:-}" = once ]; then copy; exit; fi
while true; do copy || true; sleep 86400; done
