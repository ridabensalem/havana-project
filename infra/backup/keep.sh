#!/bin/sh
# PostgreSQL calls this for each finished piece of its log: keep.sh path name
set -eu -o pipefail
place=/backups/wal; mkdir -p "$place"
sum=$(sha256sum < "$1")
if [ -f "$place/$2.age" ]; then
  # The same piece again, after a crash. Another piece with this name is never overwritten.
  [ "$sum" = "$(cat "$place/$2.sum")" ]; exit
fi
zstd -q -c "$1" | age -r "$BACKUP_PUBLIC_KEY" > "$place/$2.part"
echo "$sum" > "$place/$2.sum"
sync "$place/$2.part"
mv "$place/$2.part" "$place/$2.age"
