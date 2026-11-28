#!/bin/zsh
# Matikan n8n + Colima untuk membebaskan RAM. Klik dua kali.
ROOT="${0:A:h}"
cd "$ROOT" || exit 1
export PATH="/opt/homebrew/bin:$PATH"

echo "⏹  Mematikan pendengar Discord..."
[ -f data/listener.pid ] && kill "$(cat data/listener.pid)" 2>/dev/null; rm -f data/listener.pid
echo "⏹  Mematikan n8n..."
docker compose down
echo "⏹  Mematikan Colima..."
launchctl bootout "gui/$(id -u)/com.kantorai.colima" 2>/dev/null   # agar tidak dinyalakan ulang otomatis
colima stop
echo "✅ Kantor dimatikan. RAM ±2 GB kembali bebas."
read -k1 "?Tekan tombol apa saja untuk menutup..."
