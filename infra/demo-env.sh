#!/bin/sh
# Prints the settings for a public demo with new random secrets.
# ./infra/demo-env.sh demo.example.org > .env
set -eu
name=${1:?The public name, for example demo.example.org}
word() { openssl rand -hex 32; }
key() { openssl rand -base64 32 | tr '+/' '-_'; }
cat <<END
SITE_ADDRESS=$name
PUBLIC_URL=https://$name
ALLOWED_HOSTS=$name,localhost,api
CSRF_TRUSTED_ORIGINS=https://$name
SHELTER_PHONE=[SHELTER PHONE]
SECRET_KEY=$(word)
TWO_STEP_KEY=$(key)
PAPERS_KEY=$(key)
DEMO_MODE=1
DEMO_CLOCK=running
DEMO_ROUND_MINUTES=60
WEB_PROCESSES=2
DB_NAME=havana
DB_ADMIN_PASSWORD=$(word)
DB_OWNER_USER=havana_owner
DB_OWNER_PASSWORD=$(word)
DB_APP_USER=havana_app
DB_APP_PASSWORD=$(word)
END
