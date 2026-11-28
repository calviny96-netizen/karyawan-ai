#!/bin/zsh
# TIDAK untuk laporan klien — laporan wajib pakai tools/flexpdf.mjs (FlexiblePDF). Ini hanya utilitas cadangan.
#   tools/html2pdf.sh laporan.html laporan.pdf
# CSS @page (ukuran, margin, header/footer via position:fixed) & page-break didukung.
set -e
IN="${1:?pakai: html2pdf.sh input.html output.pdf}"; OUT="${2:?output.pdf}"
IN="${IN:A}"; OUT="${OUT:A}"
BIN="${FLEXPDF_BROWSER:-}"
for b in "/Applications/BrowserOS neo.app/Contents/MacOS/BrowserOS neo" /usr/bin/chromium /usr/bin/chromium-browser /usr/bin/google-chrome; do
  [ -z "$BIN" ] && [ -x "$b" ] && BIN="$b"
done
PROF="$(mktemp -d -t kantor-pdf)"
trap 'rm -rf "$PROF"' EXIT
"$BIN" --headless=new --disable-gpu --no-first-run --no-pdf-header-footer --run-all-compositor-stages-before-draw \
  --virtual-time-budget=8000 --user-data-dir="$PROF" --print-to-pdf="$OUT" "file://$IN" >/dev/null 2>&1
[ -s "$OUT" ] && echo "✅ PDF: $OUT ($(du -h "$OUT" | cut -f1))" || { echo "❌ gagal membuat PDF"; exit 1; }
