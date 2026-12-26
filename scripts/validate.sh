
#!/usr/bin/env bash

# ContainerSentinel v0.1.0
# Non-destructive infrastructure and application smoke test.

set -euo pipefail

PROJECT_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

trap 'printf "\n[FAIL] Validation stopped at line %s\n" "$LINENO" >&2' ERR

COMPOSE=(
    sudo docker compose
    --project-name containersentinel
    -f "$PROJECT_ROOT/compose.yaml"
)

echo "========================================"
echo " ContainerSentinel - Baseline Validation"
echo "========================================"

echo
echo "[1/8] Infrastructure services"

for service in docker containerd nftables; do
    systemctl is-active --quiet "$service"
    echo "[PASS] $service is active"
done

echo
echo "[2/8] Dedicated filesystems"

for path in /srv/container-data /srv/evidence; do
    mountpoint -q "$path"
    echo "[PASS] $path is mounted"
done

echo
echo "[3/8] Evidence mount restrictions"

OPTIONS="$(findmnt -n -o OPTIONS \
    --mountpoint /srv/evidence)"

for option in nosuid nodev noexec; do
    grep -qw "$option" <<< "$OPTIONS"
    echo "[PASS] $option enabled"
done

echo
echo "[4/8] Docker storage configuration"

DOCKER_ROOT="$(sudo docker info \
    --format '{{.DockerRootDir}}')"

test "$DOCKER_ROOT" = "/srv/container-data/docker"

echo "[PASS] Docker storage root: $DOCKER_ROOT"

echo
echo "[5/8] Compose configuration"

"${COMPOSE[@]}" config --quiet

echo "[PASS] Compose configuration valid"

echo
echo "[6/8] Application execution identity"

API_CONTAINER="$(sudo docker ps \
    --filter 'label=com.docker.compose.project=containersentinel' \
    --filter 'label=com.docker.compose.service=api' \
    --format '{{.ID}}')"

if [[ ! "$API_CONTAINER" =~ ^[0-9a-f]{12,64}$ ]]; then
    echo "[FAIL] Expected exactly one running API container" >&2
    exit 1
fi

API_UID="$(sudo timeout 15s docker exec "$API_CONTAINER" id -u)"
API_GID="$(sudo timeout 15s docker exec "$API_CONTAINER" id -g)"

test "$API_UID" = "10001"
test "$API_GID" = "10001"

echo "[PASS] API UID/GID: $API_UID:$API_GID"

echo "[7/8] Application health"

curl -fsS --max-time 15 \
    http://127.0.0.1:8000/health

echo
echo "[PASS] Application health"

echo
echo "[8/8] Database readiness"

curl -fsS --max-time 15 \
    http://127.0.0.1:8000/ready

echo
echo "[PASS] Database readiness"

echo
"${COMPOSE[@]}" ps

echo
echo "========================================"
echo "[SUCCESS] Baseline validation completed"
echo "========================================"

