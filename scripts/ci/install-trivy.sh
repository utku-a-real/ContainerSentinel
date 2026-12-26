#!/usr/bin/env bash

set -Eeuo pipefail
umask 077

VERSION="0.77.0"

test "$(uname -m)" = "x86_64"

: "${RUNNER_TEMP:?GitHub runner temporary directory required}"
: "${GITHUB_PATH:?GitHub runner path file required}"

WORKDIR="$(mktemp -d "$RUNNER_TEMP/trivy-XXXXXXXX")"
cd "$WORKDIR"

BASE="https://github.com/aquasecurity/trivy/releases/download/v$VERSION"
MANIFEST="trivy_${VERSION}_checksums.txt"
ARCHIVE="trivy_${VERSION}_Linux-64bit.tar.gz"

curl --fail --silent --show-error --location --retry 3 \
    --proto '=https' --proto-redir '=https' \
    "$BASE/$MANIFEST" -o "$MANIFEST"

printf '%s  %s\n' \
    '8bae635124385ea8e63dfbf5308ea30df8de6326a01be38368360b67de65977a' \
    "$MANIFEST" | sha256sum -c -

curl --fail --silent --show-error --location --retry 3 \
    --proto '=https' --proto-redir '=https' \
    "$BASE/$ARCHIVE" -o "$ARCHIVE"

awk -v asset="$ARCHIVE" '
    $2 == asset || $2 == "*" asset {
        print $1 "  " asset
    }
' "$MANIFEST" > selected.sha256

test "$(wc -l < selected.sha256)" -eq 1

sha256sum -c selected.sha256

tar -xzf "$ARCHIVE" trivy

chmod 755 trivy

"$WORKDIR/trivy" --version

printf '%s\n' "$WORKDIR" >> "$GITHUB_PATH"
