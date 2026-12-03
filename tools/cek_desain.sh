#!/usr/bin/env bash
# Cek desain HTML dengan RYUX design-intelligence (statis, tanpa API key, tanpa kirim data).
# Pakai: bash tools/cek_desain.sh hasil.html [hasil2.html ...]
# Lulus = "0 fail". Peringatan (warn) diperbaiki sebisanya, sisanya dilaporkan di hasil kerja.
set -euo pipefail
VERSI="2.25.5"
[ $# -ge 1 ] || { echo "Pakai: bash tools/cek_desain.sh file.html [...]"; exit 2; }
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
for f in "$@"; do [ -f "$f" ] || { echo "Tidak ada: $f"; exit 2; }; cp "$f" "$TMP/"; done
npx -y "@ryuxdsgn/design-intelligence@$VERSI" scan "$TMP" 2>&1 | sed "s#$TMP/##g"
