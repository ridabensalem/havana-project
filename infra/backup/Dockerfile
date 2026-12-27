FROM postgres:17-alpine
# age encrypts for a public key. So this computer can write backups, but not read them.
RUN apk add --no-cache age && mkdir /backups && chown postgres:postgres /backups
COPY --chmod=755 keep.sh base.sh restore.sh /usr/local/bin/
