#!/usr/bin/env bash

set -Eeuo pipefail
umask 077

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

PORT="${CS_CI_PORT:-18000}"

if [[ ! "$PORT" =~ ^[1-9][0-9]{3,4}$ ]] ||
   (( PORT > 65535 || PORT == 8000 )); then
    echo "[FAIL] Invalid or reserved CI port" >&2
    exit 1
fi

WORKDIR="$(mktemp -d /tmp/cs-ci-XXXXXXXX)"
SUFFIX="$(basename "$WORKDIR" | tr '[:upper:]' '[:lower:]')"
PROJECT="containersentinel-${SUFFIX}"
API_IMAGE="containersentinel-api:${SUFFIX}"

STARTED=0

cleanup() {
    local status=$?
    trap - EXIT

    if (( STARTED )); then
        if ! "${COMPOSE[@]}" down --volumes; then
            echo "[FAIL] Cleanup failed; retained $WORKDIR" >&2
            exit 1
        fi
    fi

    rm -rf -- "$WORKDIR"
    exit "$status"
}

trap cleanup EXIT

unset CS_API_IMAGE CS_API_PORT CS_IDENTITY_FILE
unset CS_DB_APP_SECRET CS_DB_ADMIN_SECRET

mkdir -m 0700 "$WORKDIR/home" "$WORKDIR/mounts"

echo "[1/6] Provisioning disposable credentials"

HOME="$WORKDIR/home" python3 scripts/auth/provision-identity.py

python3 - "$WORKDIR" <<'PY'
import secrets
import sys
from pathlib import Path

root = Path(sys.argv[1])

for name in ("db_app_password", "db_admin_password"):
    (root / name).write_text(secrets.token_hex(32))
PY

sudo install -o 0 -g 10001 -m 0440 \
    "$WORKDIR/home/.config/containersentinel/auth-v050/identities.json" \
    "$WORKDIR/mounts/identities.json"

sudo install -o 999 -g 10001 -m 0440 \
    "$WORKDIR/db_app_password" \
    "$WORKDIR/mounts/db_app_password"

sudo install -o 0 -g 999 -m 0440 \
    "$WORKDIR/db_admin_password" \
    "$WORKDIR/mounts/db_admin_password"

rm -f "$WORKDIR/db_app_password" "$WORKDIR/db_admin_password"

cat > "$WORKDIR/compose.env" <<EOF
CS_API_IMAGE=$API_IMAGE
CS_API_PORT=$PORT
CS_IDENTITY_FILE=$WORKDIR/mounts/identities.json
CS_DB_APP_SECRET=$WORKDIR/mounts/db_app_password
CS_DB_ADMIN_SECRET=$WORKDIR/mounts/db_admin_password
EOF

COMPOSE=(
    sudo docker compose
    --project-name "$PROJECT"
    --env-file "$WORKDIR/compose.env"
    -f "$ROOT/compose.yaml"
)

echo "[2/6] Validating configuration and building images"

"${COMPOSE[@]}" config --quiet
"${COMPOSE[@]}" pull db
"${COMPOSE[@]}" build --pull --no-cache api

echo "[3/6] Starting isolated workloads"

STARTED=1
"${COMPOSE[@]}" up -d --no-build --pull never \
    --wait --wait-timeout 180

"${COMPOSE[@]}" ps

echo "[CHECK] Verifying API runtime identity"

API_UID=$(timeout 20s "${COMPOSE[@]}" exec -T     --interactive=false api id -u </dev/null)

API_GID=$(timeout 20s "${COMPOSE[@]}" exec -T     --interactive=false api id -g </dev/null)

echo "API UID/GID: $API_UID:$API_GID"

test "$API_UID" = 10001
test "$API_GID" = 10001

echo "[PASS] API runtime identity"

echo "[4/6] Executing API validation suites"

for test_file in tests/api/*.py; do
    echo "=== $test_file ==="

    HOME="$WORKDIR/home" \
    CS_TEST_REPORTS_URL="http://127.0.0.1:$PORT/api/v1/reports" \
        python3 "$test_file"
done

echo "[5/6] Executing database validation suites"

for test_file in tests/database/*.sql; do
    echo "=== $test_file ==="

    "${COMPOSE[@]}" exec -T --user 999:999 db sh -ec '
        export PGPASSWORD="$(cat /run/secrets/db_app_password)"

        exec psql -X -w \
            -h 127.0.0.1 \
            -U sentinel_app \
            -d sentinel \
            -v ON_ERROR_STOP=1
    ' < "$test_file"
done

echo "[6/6] Integration tests passed"

echo "API candidate: $API_IMAGE"

sudo docker image inspect \
    --format 'Image ID: {{.Id}}' "$API_IMAGE"

if [[ -n "${GITHUB_OUTPUT:-}" ]]; then
    printf 'api_image=%s\n' "$API_IMAGE" >> "$GITHUB_OUTPUT"
fi
