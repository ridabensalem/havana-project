#!/bin/sh
# Opens the outreach app on your own phone, over the Wi-Fi that both use.
#   ./infra/phone.sh          start
#   ./infra/phone.sh stop     stop, and delete the certificate files
#
# A phone keeps an app for offline use only over HTTPS, so this makes a certificate that is good
# for this one address and for 14 days. Nothing leaves your network.
set -eu
cd "$(dirname "$0")/.."
folder=infra/phone

if [ "${1:-}" = stop ]; then
  export PHONE_HOST=127.0.0.1
  docker compose -f docker-compose.yml -f docker-compose.phone.yml rm --stop --force phone
  docker compose up --detach --wait
  rm -f "$folder/havana.crt" "$folder/site.crt" "$folder/site.key"
  echo "Stopped. Now also remove the certificate from the phone. README.md says how."
  exit
fi

for network in en0 en1; do
  [ -n "${PHONE_HOST:-}" ] || PHONE_HOST=$(ipconfig getifaddr "$network" 2>/dev/null || true)
done
[ -n "${PHONE_HOST:-}" ] || PHONE_HOST=$(hostname -I 2>/dev/null | cut -d' ' -f1 || true)
case ${PHONE_HOST:-none} in
  *[!0-9.]* | none) echo "Set PHONE_HOST to the network address of this computer."; exit 1 ;;
esac
export PHONE_HOST

mkdir -p "$folder"
secret=$(mktemp -d)
trap 'rm -rf "$secret"' EXIT
umask 077
key() { openssl ecparam -name prime256v1 -genkey -noout -out "$1"; }

# The phone will trust this certificate. It may only speak for this one address, and the key that
# could make more certificates is deleted when this script ends.
key "$secret/root.key"
cat > "$secret/root.cnf" <<END
[req]
distinguished_name = name
prompt = no
x509_extensions = root
[name]
CN = Havana Home phone test
[root]
basicConstraints = critical, CA:true, pathlen:0
keyUsage = critical, keyCertSign
subjectKeyIdentifier = hash
nameConstraints = critical, permitted;IP:$PHONE_HOST/255.255.255.255, permitted;DNS:phone.invalid
END
openssl req -x509 -new -key "$secret/root.key" -sha256 -days 14 \
  -config "$secret/root.cnf" -out "$folder/havana.crt"

key "$folder/site.key"
cat > "$secret/site.cnf" <<END
basicConstraints = critical, CA:false
keyUsage = critical, digitalSignature
extendedKeyUsage = serverAuth
subjectAltName = IP:$PHONE_HOST
END
openssl req -new -key "$folder/site.key" -subj "/CN=$PHONE_HOST" -out "$secret/site.csr"
openssl x509 -req -in "$secret/site.csr" -CA "$folder/havana.crt" -CAkey "$secret/root.key" \
  -set_serial "0x$(openssl rand -hex 16)" -sha256 -days 14 -extfile "$secret/site.cnf" \
  -out "$folder/site.crt" 2>/dev/null
openssl verify -CAfile "$folder/havana.crt" "$folder/site.crt" >/dev/null

docker compose -f docker-compose.yml -f docker-compose.phone.yml up --detach --wait
cat <<END

On the phone, in the same Wi-Fi:
  1. Open http://$PHONE_HOST:8081/havana.crt and install the certificate.
  2. Open https://$PHONE_HOST:8443/outreach/

README.md explains each step. When you are done: ./infra/phone.sh stop
END
