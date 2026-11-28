#!/bin/bash
# Pindahkan Kantor AI ke server Linux Mint (XFCE) dari backup total (tools/backup_total.sh di Mac).
#
#   bash ~setup-server.sh [kantor-ai-XXXX.tar.gz.enc]     (tanpa argumen: backup terbaru di folder ini)
#
# Jalankan sebagai user biasa (bukan root); sudo diminta saat perlu. Aman diulang.
# Langkah: pasang aplikasi → buka backup → pulihkan proyek di path yang SAMA seperti di Mac
# (/Users/calvin/Documents/Karyawan AI, supaya sesi, histori, dan config tetap cocok) → pulihkan ~/.claude, ~/.codex,
# T3 Code, rclone → Docker + n8n → listener Discord sebagai layanan systemd → server tidak pernah sleep.
set -euo pipefail
umask 077
DI_SINI="$(cd "$(dirname "$0")" && pwd)"
ARSIP="${1:-$(ls -t "$DI_SINI"/kantor-ai-*.tar.gz.enc 2>/dev/null | head -1)}"
WAKTU="$(date +%Y%m%d-%H%M)"
langkah() { printf '\n\033[1m▶ %s\033[0m\n' "$*"; }
tanya() { read -rp "$1 [y/N] " j; [[ "$j" =~ ^[yY]$ ]]; }

[ "$(id -u)" -ne 0 ] || { echo "❌ Jangan jalankan sebagai root. Pakai user biasa."; exit 1; }
[ -f "$ARSIP" ] || { echo "❌ File backup tidak ditemukan. Taruh kantor-ai-*.tar.gz.enc di $DI_SINI"; exit 1; }
grep -qiE "mint|ubuntu|debian" /etc/os-release || echo "⚠️  Bukan Linux Mint/Ubuntu, lanjut dengan risiko sendiri."
ARCH="$(dpkg --print-architecture)"   # amd64 / arm64

langkah "1/9 Cek keutuhan backup"
if [ -f "$ARSIP.sha256" ]; then (cd "$(dirname "$ARSIP")" && sha256sum -c "$(basename "$ARSIP").sha256"); else echo "(tidak ada .sha256, lewati)"; fi

langkah "2/9 Pasang aplikasi (apt)"
sudo apt-get update -qq || echo "⚠️  apt update ada peringatan, lanjut"
ada_pkg() { dpkg-query -W -f='${Status}' "$1" 2>/dev/null | grep -q "install ok installed"; }
pasang_pkg() {  # pasang satu per satu: paket yang sudah ada dilewati, yang bentrok dilaporkan tanpa menghentikan semua
  for p in "$@"; do
    ada_pkg "$p" && continue
    if sudo apt-get install -y -qq "$p" >/dev/null 2>&1; then echo "   ✓ $p"; else
      echo "   ❌ $p gagal dipasang. Penyebabnya:"; sudo apt-get install -s "$p" 2>&1 | grep -vE "^(Reading|Building|Membaca|Membangun)" | tail -6 | sed 's/^/      /'
      GAGAL+=("$p")
    fi
  done
}
GAGAL=()
pasang_pkg python3 git sqlite3 curl openssl rsync rclone ca-certificates jq
# Docker: server ini mungkin sudah punya Docker (misal docker-ce untuk Notion). Jangan pasang docker.io di atasnya,
# karena bentrok dengan containerd.io dan itulah penyebab "pkgProblemResolver ... held packages".
if command -v docker >/dev/null; then echo "   ✓ Docker sudah ada: $(docker --version)"; else pasang_pkg docker.io; fi
if docker compose version >/dev/null 2>&1 || sudo docker compose version >/dev/null 2>&1; then echo "   ✓ docker compose sudah ada"
else pasang_pkg docker-compose-v2; ada_pkg docker-compose-v2 || pasang_pkg docker-compose-plugin; fi
command -v chromium >/dev/null || command -v chromium-browser >/dev/null || command -v google-chrome >/dev/null \
  || pasang_pkg chromium || echo "   ⚠️  Chromium belum ada (dipakai untuk PDF/dashboard), boleh menyusul."
for wajib in python3 git sqlite3 curl openssl rsync jq docker; do
  command -v "$wajib" >/dev/null || { echo "❌ $wajib belum terpasang, ini wajib. Kirim pesan error di atas ke Claude."; exit 1; }
done
[ ${#GAGAL[@]} -eq 0 ] || echo "   ⚠️  Belum terpasang (tidak wajib, lanjut): ${GAGAL[*]}"
if ! command -v node >/dev/null || [ "$(node -v | tr -d v | cut -d. -f1)" -lt 20 ]; then
  curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash - && sudo apt-get install -y -qq nodejs
fi
sudo npm install -g --silent @anthropic-ai/claude-code @openai/codex
sudo systemctl enable --now docker
sudo usermod -aG docker "$USER"

langkah "3/9 Pasang T3 Code (.deb dari GitHub)"
if command -v t3code >/dev/null || dpkg -l | grep -qi "t3.code"; then echo "(sudah terpasang)"; else
  URL="$(curl -fsSL https://api.github.com/repos/pingdotgg/t3code/releases/latest \
        | jq -r --arg a "$ARCH" '.assets[] | select(.name | test("T3-Code-.*-" + $a + "\\.deb$")) | .browser_download_url' | head -1)"
  if [ -n "$URL" ]; then curl -fsSL -o /tmp/t3code.deb "$URL" && sudo apt-get install -y -qq /tmp/t3code.deb && rm -f /tmp/t3code.deb
  else echo "⚠️  .deb T3 Code untuk $ARCH tidak ditemukan. Unduh manual: https://github.com/pingdotgg/t3code/releases"; fi
fi

langkah "4/9 Buka backup (butuh sandi backup)"
TMP="$HOME/.kantor-restore"; rm -rf "$TMP"; mkdir -p "$TMP"
trap 'rm -rf "$TMP"' EXIT
read -rsp "Sandi backup: " SANDI; echo
openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 -pass fd:3 -in "$ARSIP" 3<<<"$SANDI" | tar -C "$TMP" -xzf - \
  || { echo "❌ Sandi salah atau file rusak."; exit 1; }
unset SANDI
HOME_ASAL="$(sed -n 's/^home_asal=//p' "$TMP/ASAL.txt")"
PROYEK="$(sed -n 's/^proyek_asal=//p' "$TMP/ASAL.txt")"
echo "   Backup dari: $(sed -n 's/^mesin=//p' "$TMP/ASAL.txt"), $(sed -n 's/^dibuat=//p' "$TMP/ASAL.txt")"

langkah "5/9 Pulihkan proyek ke $PROYEK"
# Path dibuat sama persis seperti di Mac: semua sesi Claude/Codex/T3 dan config MCP menunjuk ke path ini.
sudo mkdir -p "$(dirname "$PROYEK")"
sudo chown "$USER:$USER" "$HOME_ASAL" "$(dirname "$PROYEK")" 2>/dev/null || true
if [ -d "$PROYEK" ] && [ -n "$(ls -A "$PROYEK" 2>/dev/null)" ]; then
  echo "   Proyek sudah ada → disimpan dulu ke $PROYEK.sebelum-$WAKTU"; mv "$PROYEK" "$PROYEK.sebelum-$WAKTU"
fi
mkdir -p "$PROYEK" && rsync -a "$TMP/proyek/" "$PROYEK/"
chmod 600 "$PROYEK/.env" 2>/dev/null || true
ln -sfn "$PROYEK" "$HOME/Karyawan AI"
echo "   ✓ Pintasan: ~/Karyawan AI"

langkah "6/9 Pulihkan sesi & histori (Claude Code, Codex, T3 Code, rclone)"
SIMPAN="$HOME/.kantor-sebelum-restore-$WAKTU"
pulihkan() {  # pulihkan <relatif-di-arsip> <tujuan>
  local src="$TMP/home/$1" dst="$2"
  [ -e "$src" ] || return 0
  if [ -e "$dst" ]; then mkdir -p "$SIMPAN/$(dirname "$1")"; cp -a "$dst" "$SIMPAN/$1"; fi
  mkdir -p "$(dirname "$dst")"
  if [ -d "$src" ]; then mkdir -p "$dst" && rsync -a "$src/" "$dst/"; else cp -a "$src" "$dst"; fi
  echo "   ✓ $dst"
}
pulihkan .claude "$HOME/.claude"
pulihkan .claude.json "$HOME/.claude.json"
pulihkan .codex "$HOME/.codex"
pulihkan .t3/userdata "$HOME/.t3/userdata"
pulihkan .config/t3code-v2 "$HOME/.config/t3code-v2"
pulihkan .config/rclone "$HOME/.config/rclone"
pulihkan .config/opencode "$HOME/.config/opencode"
[ -d "$SIMPAN" ] && echo "   (isi lama disimpan di $SIMPAN)"
# Path lama Mac (/Users/calvin/.claude, .codex, …) diarahkan ke home Linux.
if [ "$HOME_ASAL" != "$HOME" ]; then
  for x in .claude .claude.json .codex .t3 .config .cache; do
    if [ -e "$HOME/$x" ] && [ ! -e "$HOME_ASAL/$x" ]; then ln -s "$HOME/$x" "$HOME_ASAL/$x"; fi
  done
fi
# Codex: matikan baris khusus Mac (aplikasi .app / Computer Use) supaya Codex tidak error di Linux.
CFG="$HOME/.codex/config.toml"
if [ -f "$CFG" ] && grep -qE '/Applications/|\.app[/"]' "$CFG"; then
  cp "$CFG" "$CFG.mac-$WAKTU"
  sed -E -i '/(\/Applications\/|\.app[\/"])/ s/^/# (khusus Mac) /' "$CFG"
  echo "   ✓ Baris khusus Mac di ~/.codex/config.toml dinonaktifkan (asli: config.toml.mac-$WAKTU)"
fi

langkah "7/9 Server tidak boleh sleep"
sudo systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target >/dev/null 2>&1 || true
sudo mkdir -p /etc/systemd/logind.conf.d
printf '[Login]\nHandleLidSwitch=ignore\nHandleLidSwitchExternalPower=ignore\nHandleLidSwitchDocked=ignore\nIdleAction=ignore\n' \
  | sudo tee /etc/systemd/logind.conf.d/kantor-ai.conf >/dev/null
if command -v xfconf-query >/dev/null && [ -n "${DISPLAY:-}" ]; then
  for k in inactivity-on-ac inactivity-on-battery blank-on-ac dpms-on-ac-sleep dpms-on-ac-off; do
    xfconf-query -c xfce4-power-manager -p "/xfce4-power-manager/$k" -n -t int -s 0 2>/dev/null || true
  done
fi
echo "   ✓ Sleep/suspend dimatikan, tutup layar laptop tidak membuat sleep"

langkah "8/9 Layanan kantor (n8n + listener Discord)"
echo "   ⚠️  Kantor di Mac WAJIB dimatikan dulu (~matikan-kantor.command), supaya bot tidak membalas dua kali"
echo "      dan n8n tidak memproses antrean Notion dua kali."
if tanya "   Kantor di Mac sudah dimatikan?"; then
  sudo chown -R 1000:1000 "$PROYEK/data/n8n"          # n8n di container jalan sebagai uid 1000
  rm -f "$PROYEK/data/listener.pid"
  mkdir -p "$HOME/.config/systemd/user" "$PROYEK/data/log"
  cat > "$HOME/.config/systemd/user/kantor-listener.service" <<EOF
[Unit]
Description=Kantor AI - pendengar Discord
After=network-online.target

[Service]
WorkingDirectory=$PROYEK
ExecStart=/usr/bin/python3 discord/listener.py
Restart=always
RestartSec=10
StandardOutput=append:$PROYEK/data/log/listener.log
StandardError=append:$PROYEK/data/log/listener.log

[Install]
WantedBy=default.target
EOF
  sudo loginctl enable-linger "$USER"
  systemctl --user daemon-reload && systemctl --user enable --now kantor-listener.service
  (cd "$PROYEK" && [ -f data/n8n.env ] || python3 tools/n8n_kantor.py)
  # Port 5678 bisa sudah dipakai layanan lain di server (misal n8n lain) → pilih port kosong, simpan di .env
  PORT="$(sed -n 's/^KANTOR_N8N_PORT=//p' "$PROYEK/.env" | tail -1)"; PORT="${PORT:-5678}"
  if ! sudo docker ps --format '{{.Names}}' | grep -qx kantor-n8n && sudo ss -ltn | grep -q "127.0.0.1:$PORT \|0.0.0.0:$PORT \|\[::\]:$PORT \|\*:$PORT "; then
    for p in $(seq 5679 5699); do sudo ss -ltn | grep -q ":$p " || { PORT=$p; break; }; done
    sed -i '/^KANTOR_N8N_PORT=/d' "$PROYEK/.env"; echo "KANTOR_N8N_PORT=$PORT" >> "$PROYEK/.env"
    echo "   Port 5678 sudah dipakai layanan lain → n8n kantor memakai port $PORT"
  fi
  grep -q 'KANTOR_N8N_PORT' "$PROYEK/docker-compose.yml" || \
    sed -i 's/"127.0.0.1:5678:5678"/"127.0.0.1:${KANTOR_N8N_PORT:-5678}:5678"/' "$PROYEK/docker-compose.yml"
  sudo docker compose -f "$PROYEK/docker-compose.yml" --project-directory "$PROYEK" up -d || echo "   ⚠️  docker compose gagal, lihat pesan di atas"
  for i in $(seq 1 30); do curl -s "http://127.0.0.1:$PORT/healthz" | grep -q ok && break; sleep 3; done
  curl -s "http://127.0.0.1:$PORT/healthz" | grep -q ok && echo "   ✓ n8n menyala: http://localhost:$PORT" || echo "   ⚠️  n8n belum merespons: sudo docker compose logs n8n"
  systemctl --user is-active --quiet kantor-listener && echo "   ✓ Listener Discord menyala (systemctl --user status kantor-listener)"
else
  echo "   Dilewati. Setelah kantor Mac mati, jalankan ulang script ini (aman diulang)."
fi

langkah "9/9 Uji cepat"
(cd "$PROYEK/memory-mcp" && python3 test_gaya.py | tail -1 && python3 test_multiowner.py | tail -1) || echo "⚠️  Ada tes yang gagal"
command -v claude >/dev/null && echo "   ✓ Claude Code $(claude --version 2>/dev/null | head -1)"
command -v codex >/dev/null && echo "   ✓ Codex $(codex --version 2>/dev/null | head -1)"
rclone lsd gdrive: --max-depth 0 >/dev/null 2>&1 && echo "   ✓ Google Drive tersambung" || echo "   ⚠️  Google Drive belum tersambung: rclone config reconnect gdrive:"

cat <<EOF

✅ Pemulihan selesai. Tinggal beberapa langkah manual:
  1. Logout lalu login lagi (supaya grup docker aktif), atau reboot.
  2. Login Claude Code: jalankan  claude  lalu /login  (login Mac tersimpan di Keychain, tidak ikut terbawa).
  3. Cek Codex: codex login status  (kalau belum, codex login).
  4. Buka T3 Code. Project Rina (karyawan/rina) dan Budi (karyawan/budi) beserta threadnya harus sudah ada.
     Jangan buka T3 Code di Mac bersamaan dengan server: identitas T3-nya sama.
  5. Kalau n8n tidak bisa membangunkan Rina/Budi, buat ulang webhook di T3 server, isi T3_WEBHOOK_RINA/BUDI di
     $PROYEK/.env, lalu: python3 tools/n8n_kantor.py && sudo docker compose up -d
Perintah sehari-hari:
  systemctl --user restart kantor-listener      sudo docker compose -f "$PROYEK/docker-compose.yml" restart
EOF
