#!/usr/bin/env bash

set -Eeuo pipefail
umask 077

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

CASE_DIR="$(mktemp -d)"
trap 'rm -rf -- "$CASE_DIR"' EXIT

docker compose config --format json > "$CASE_DIR/valid.json"

python3 scripts/security/check-compose-policy.py \
    < "$CASE_DIR/valid.json"

python3 - "$CASE_DIR" <<'PY'
import json
import sys
from pathlib import Path

root = Path(sys.argv[1])
config = json.loads((root / "valid.json").read_text())
config["services"]["api"]["privileged"] = True

(root / "invalid.json").write_text(json.dumps(config))
PY

if python3 scripts/security/check-compose-policy.py \
    < "$CASE_DIR/invalid.json" > "$CASE_DIR/negative.log" 2>&1
then
    echo "[FAIL] Noncompliant configuration was accepted"
    exit 1
else
    rc=$?
fi

cat "$CASE_DIR/negative.log"

test "$rc" -eq 1

grep -Fx '[BLOCK] api: privileged mode prohibited' \
    "$CASE_DIR/negative.log" >/dev/null

echo "[PASS] Noncompliant configuration correctly rejected"
