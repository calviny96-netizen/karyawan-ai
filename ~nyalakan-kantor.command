#!/bin/zsh
# Nyalakan infrastruktur kantor AI: Colima (Docker) + n8n. Klik dua kali.
ROOT="${0:A:h}"
cd "$ROOT" || exit 1
export PATH="/opt/homebrew/bin:$PATH"

echo "🐳 Menyalakan Colima (Docker)..."
# Colima jalan sebagai layanan macOS (launchd): tetap hidup & otomatis nyala saat login.
PL="$HOME/Library/LaunchAgents/com.kantorai.colima.plist"
[ -f "$PL" ] || sed "s#__ROOT__#$ROOT#g" launchd/com.kantorai.colima.plist > "$PL"
launchctl print "gui/$(id -u)/com.kantorai.colima" >/dev/null 2>&1 || launchctl bootstrap "gui/$(id -u)" "$PL"
for i in {1..40}; do colima status >/dev/null 2>&1 && break; sleep 3; done
docker context use colima >/dev/null 2>&1

echo "⚙️  Menyalakan n8n..."
[ -f data/n8n.env ] || python3 tools/n8n_kantor.py
docker compose up -d
for i in {1..30}; do curl -s http://127.0.0.1:5678/healthz | grep -q ok && break; sleep 3; done

echo "👂 Menyalakan pendengar Discord (semua channel kantor)..."
mkdir -p data/log
PIDFILE="data/listener.pid"
if [ -f "$PIDFILE" ] && kill -0 "$(cat $PIDFILE)" 2>/dev/null; then
  echo "   (sudah berjalan, PID $(cat $PIDFILE))"
else
  nohup python3 discord/listener.py >> data/log/listener.log 2>&1 &
  echo $! > "$PIDFILE"
  echo "   PID $(cat $PIDFILE) — log: data/log/listener.log"
fi

if curl -s http://127.0.0.1:5678/healthz | grep -q ok; then
  echo "✅ Kantor menyala. n8n: http://localhost:5678"
  open "http://localhost:5678"
else
  echo "⚠️  n8n belum merespons. Cek: docker compose logs n8n"
fi
read -k1 "?Tekan tombol apa saja untuk menutup..."
