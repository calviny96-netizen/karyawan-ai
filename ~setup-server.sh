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
sudo apt-get update -qq
sudo apt-get install -y -qq python3 git sqlite3 curl openssl rsync rclone ca-certificates jq docker.io \
  || { echo "❌ apt gagal"; exit 1; }
sudo apt-get install -y -qq docker-compose-v2 2>/dev/null || sudo apt-get install -y -qq docker-compose-plugin 2>/dev/null \
  || echo "⚠️  Plugin docker compose belum terpasang, pasang manual: sudo apt install docker-compose-v2"
sudo apt-get install -y -qq chromium 2>/dev/null || sudo apt-get install -y -qq chromium-browser 2>/dev/null \
  || echo "⚠️  Chromium belum terpasang (dipakai untuk PDF/dashboard)."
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
  sudo docker compose -f "$PROYEK/docker-compose.yml" --project-directory "$PROYEK" up -d
  for i in $(seq 1 30); do curl -s http://127.0.0.1:5678/healthz | grep -q ok && break; sleep 3; done
  curl -s http://127.0.0.1:5678/healthz | grep -q ok && echo "   ✓ n8n menyala: http://localhost:5678" || echo "   ⚠️  n8n belum merespons: sudo docker compose logs n8n"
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
