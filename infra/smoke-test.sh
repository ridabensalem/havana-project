#!/bin/sh
# Checks a running system from the outside: three apps, health and demo reset.
set -eu
url=${APP_URL:-http://localhost:8080}

expect() { # name, wanted, actual
  if [ "$2" = "$3" ]; then echo "PASS  $1"; else echo "FAIL  $1: wanted '$2', got '$3'"; exit 1; fi
}
status() { curl -s -o /dev/null -w '%{http_code}' "$@"; }
title() { curl -s "$url$1" | sed -n 's:.*<title>\(.*\)</title>.*:\1:p'; }

expect "public app opens" "Havana Home Residence: a warm bed tonight, a home of your own next" "$(title /)"
expect "the first page has its words without JavaScript" 1 "$(curl -s "$url/" | grep -c 'Do you need a bed tonight?')"
expect "the Arabic page has its words without JavaScript" 1 "$(curl -s "$url/ar/" | grep -c 'هل تحتاج إلى سرير الليلة؟')"
expect "the French page has its words without JavaScript" 1 "$(curl -s "$url/fr/" | grep -c 'Vous avez besoin d’un lit ce soir')"
expect "staff app opens" "Staff console, Havana Home Residence" "$(title /staff/)"
expect "staff page address opens the staff app" "Staff console, Havana Home Residence" "$(title /staff/sign-in)"
expect "outreach app opens" "Outreach, Havana Home Residence" "$(title /outreach/)"
expect "outreach app can be stored on a phone" 200 "$(status "$url/outreach/ngsw.json")"
expect "missing file is a 404" 404 "$(status "$url/staff/missing.js")"
expect "health" '{"status":"ok","database":"ok","redis":"ok"}' "$(curl -s "$url/api/v1/health")"
expect "API description" 200 "$(status "$url/api/v1/schema/")"
expect "demo reset" 204 "$(status -X POST "$url/api/v1/demo/reset")"
expect "unknown API address is a 404" 404 "$(status "$url/api/v1/nothing-here")"
expect "answers are not kept by the browser" 1 "$(curl -sI "$url/api/v1/settings" | grep -ic 'cache-control: no-store')"
expect "only our own scripts may run" 1 "$(curl -sI "$url/staff/" | grep -ic "content-security-policy: default-src 'none'; script-src 'self' 'sha256-")"
