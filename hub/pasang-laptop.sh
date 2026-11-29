#!/bin/bash
# Pasang / perbarui bot Kantor AI di laptop karyawan (macOS atau Linux).
#   curl -fsSL __HUB_URL__/pasang.sh | bash
# Yang dibutuhkan: kode kantor (dari admin) dan token Notion bot (dari CTO). Program diambil dari server kantor.
set -e
HUB="__HUB_URL__"
DIR="${KANTOR_DIR:-$HOME/Kantor AI}"

echo ""
echo "🏢 Pasang bot Kantor AI di laptop ini"
echo "   Folder: $DIR"
echo ""
if ! command -v python3 >/dev/null 2>&1; then
  if [ "$(uname)" = "Darwin" ]; then
    echo "Python belum ada. Jendela pemasangan Apple akan muncul; setelah selesai, jalankan perintah ini lagi."
    xcode-select --install || true
  else
    echo "Python belum ada. Pasang dulu: sudo apt install python3"
  fi
  exit 1
fi

KODE="${KANTOR_HUB_KODE:-}"
if [ -z "$KODE" ] && [ -f "$DIR/.env" ]; then
  KODE="$(grep -E '^KANTOR_HUB_KODE=' "$DIR/.env" | cut -d= -f2- || true)"
fi
if [ -z "$KODE" ]; then
  printf "Kode kantor (dari admin, tidak tampil saat diketik): "
  read -rs KODE < /dev/tty
  echo ""
fi

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
if ! curl -fsS -H "Authorization: Bearer $KODE" "$HUB/v1/paket" -o "$TMP/paket.tgz"; then
  echo "❌ Gagal mengambil program dari server kantor. Cek kode kantor dan koneksi internet."
  exit 1
fi
mkdir -p "$DIR"
tar -xzf "$TMP/paket.tgz" -C "$DIR"
echo "✓ Program terbaru sudah diambil"

KANTOR_HUB_KODE="$KODE" python3 "$DIR/hub/pasang_laptop.py" --hub "$HUB" < /dev/tty
