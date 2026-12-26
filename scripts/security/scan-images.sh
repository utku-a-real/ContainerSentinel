#!/usr/bin/env bash

set -Eeuo pipefail
umask 077

if [[ $# -ne 3 ]]; then
    echo "Usage: $0 OUTPUT_DIR API_IMAGE DB_IMAGE"
    exit 2
fi

OUT=$(realpath -m -- "$1")
API_IMAGE="$2"
DB_IMAGE="$3"

command -v trivy >/dev/null
command -v docker >/dev/null
command -v python3 >/dev/null

mkdir -m 0700 -- "$OUT"
cd "$OUT"

date -u > assessment-time.txt

echo "[1/4] Refreshing vulnerability database"

trivy image --download-db-only
trivy --version | tee trivy-version.txt

scan_image() {
    local name="$1"
    local image="$2"
    local original_id

    original_id=$(docker image inspect \
        --format '{{.Id}}' "$image")

    docker image inspect \
        --format 'ID={{.Id}} Digests={{json .RepoDigests}} Platform={{.Os}}/{{.Architecture}}' \
        "$image" > "${name}-identity.txt"

    trivy image \
        --image-src docker \
        --scanners vuln \
        --pkg-types os,library \
        --severity UNKNOWN,LOW,MEDIUM,HIGH,CRITICAL \
        --ignore-unfixed=false \
        --ignorefile "" \
        --skip-db-update \
        --exit-code 0 \
        --no-progress \
        --format json \
        --output "${name}-vulns.json" \
        "$image" 2>&1 | tee "${name}-scan.log"

    if [[ "$(docker image inspect \
        --format '{{.Id}}' "$image")" != "$original_id" ]]
    then
        echo "[FAIL] Image identity changed during scan"
        return 1
    fi
}

echo "[2/4] Scanning API image"
scan_image api "$API_IMAGE"

echo "[3/4] Scanning database image"
scan_image db "$DB_IMAGE"

echo "[4/4] Assessment completed"
echo "Reports: $OUT"
