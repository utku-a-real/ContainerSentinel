#!/usr/bin/env bash

set -Eeuo pipefail
umask 077

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"

if [[ $# -ne 1 ]]; then
    echo "Usage: $0 OUTPUT_DIR" >&2
    exit 2
fi

OUT="$(realpath -m -- "$1")"
mkdir -m 0700 -- "$OUT"

cd "$ROOT"

status=0

echo "[1/3] Scanning for secrets"

trivy fs \
    --scanners secret \
    --severity UNKNOWN,LOW,MEDIUM,HIGH,CRITICAL \
    --skip-dirs .git \
    --ignorefile "" \
    --exit-code 1 \
    --no-progress \
    --format json \
    --output "$OUT/secrets.json" \
    . || status=1

echo "[2/3] Scanning for misconfigurations"

trivy fs \
    --scanners misconfig \
    --severity HIGH,CRITICAL \
    --skip-dirs .git,infra/kubernetes \
    --ignorefile "" \
    --exit-code 1 \
    --no-progress \
    --format json \
    --output "$OUT/misconfigurations.json" \
    . || status=1

echo "[3/3] Auditing Kubernetes manifests"

trivy config \
    --severity UNKNOWN,LOW,MEDIUM,HIGH,CRITICAL \
    --ignorefile "" \
    --exit-code 0 \
    --format json \
    --output "$OUT/kubernetes-misconfigurations.json" \
    infra/kubernetes || status=1


python3 - "$OUT" <<'PY'
import json
import sys
from pathlib import Path

root = Path(sys.argv[1])

for filename, category, key in [
    ("secrets.json", "SECRET", "Secrets"),
    ("misconfigurations.json", "MISCONFIG", "Misconfigurations"),
    ("kubernetes-misconfigurations.json", "K8S-WARN", "Misconfigurations"),
]:
    report = json.loads((root / filename).read_text())
    count = 0

    for result in report.get("Results") or []:
        for finding in result.get(key) or []:
            count += 1
            identifier = finding.get("RuleID", finding.get("ID", "unknown"))
            print(f"[{category}] {result['Target']}: "
                  f"{identifier} ({finding.get('Severity')})")

    print(f"[SUMMARY] {category}: {count}")

PY

exit "$status"
