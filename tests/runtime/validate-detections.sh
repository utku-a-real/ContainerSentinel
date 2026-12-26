#!/usr/bin/env bash

# ContainerSentinel v0.3.0
# Runtime detection regression tests
# Run exclusively in the authorized laboratory.

set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/../.."

UNIT="falco-modern-bpf.service"

sudo -v
systemctl is-active --quiet "$UNIT"

cursor() {
    sudo journalctl -u "$UNIT" \
        -n 1 -o cat --show-cursor --no-pager |
        sed -n 's/^-- cursor: //p'
}

alerts() {
    sudo journalctl -u "$UNIT" \
        --after-cursor="$1" -o cat --no-pager |
        jq -Rr 'fromjson? |
            .rule? | strings |
            select(startswith("CS-R")) |
            split(" ")[0]' |
        sort -u
}

echo "=== Negative tests ==="

MARK=$(cursor)
test -n "$MARK"

curl -fsS http://127.0.0.1:8000/health
echo
curl -fsS http://127.0.0.1:8000/ready
echo

sudo docker compose exec -T --interactive=false api python -c '
import socket

with open("/app/main.py", "r") as f:
    f.read()

with socket.create_connection(("db", 5432), timeout=3):
    pass

print("PASS: Normal application operations")
'

echo "Waiting 20 seconds for Falco event delivery..."

sleep 20

OBSERVED=$(alerts "$MARK")

if [[ -n "$OBSERVED" ]]; then
    echo "FAIL: Unexpected custom alerts:"
    echo "$OBSERVED"
    exit 1
fi

echo "PASS: Negative tests"

echo "=== Positive tests ==="

MARK=$(cursor)
test -n "$MARK"

# CS-R001
sudo docker compose exec -T --interactive=false api id

# CS-R002
sudo docker compose exec -T --interactive=false db id

# CS-R003
sudo docker compose exec -T --interactive=false --user 0 api \
    python -c 'print("Authorized identity test")'

# CS-R004 — Authorized protected-file opening test
sudo docker compose exec -T --interactive=false api python -c '
with open("/etc/pam.d/other", "rb"):
    pass

print("Protected file opened for detection validation")
'

# CS-R005 — Prevented by v0.5 read-only rootfs
sudo docker compose exec -T --interactive=false --user 0 api python -c '
import errno
import os
import uuid

path = "/app/cs-r005-" + uuid.uuid4().hex

try:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
except OSError as exc:
    if exc.errno != errno.EROFS:
        raise

    print("PASS: Application write blocked by read-only filesystem")
else:
    os.close(fd)
    os.unlink(path)
    raise SystemExit("FAIL: Application filesystem is writable")
'

# CS-R006
sudo docker compose exec -T --interactive=false api python -c '
import socket

with socket.socket() as server:
    server.bind(("127.0.0.1", 0))
    server.listen(1)

    with socket.socket() as client:
        client.connect(server.getsockname())
        connection, _ = server.accept()
        connection.close()
'

sleep 5

EXPECTED=$(printf '%s\n' CS-R001 CS-R002 CS-R003 CS-R004 CS-R006)
OBSERVED=$(alerts "$MARK")

echo "Observed detections:"
echo "$OBSERVED"

if [[ "$EXPECTED" != "$OBSERVED" ]]; then
    echo "FAIL: Detection coverage mismatch"
    diff -u <(echo "$EXPECTED") <(echo "$OBSERVED") || true
    exit 1
fi

echo "PASS: Five custom detections and read-only filesystem prevention"
echo "=== Runtime validation completed ==="
