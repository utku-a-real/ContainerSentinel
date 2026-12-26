#!/bin/bash
set -euo pipefail

app_password="$(cat /run/secrets/db_app_password && printf .)"
app_password="${app_password%.}"

if [ -z "$app_password" ]; then
    echo "Application database credential is empty" >&2
    exit 1
fi

PGHOST= PGHOSTADDR= APP_DB_PASSWORD="$app_password" psql \
    --no-password \
    --no-psqlrc \
    --username "$POSTGRES_USER" \
    --dbname "$POSTGRES_DB" \
    --set=ON_ERROR_STOP=1 \
    --file /docker-entrypoint-initdb.d/10-role.sql.inc
