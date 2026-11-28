#!/bin/bash
# Backup TOTAL Kantor AI dari Mac ini → 1 file terenkripsi, untuk dipindah ke server Linux.
#
#   bash tools/backup_total.sh [file-sandi]       (tanpa argumen: sandi ditanya)
#
# Isi: folder proyek lengkap (termasuk .env, instansi.json, data/ + office.db + n8n, karyawan/, perpustakaan/,
# shared-deliverables/, .git), sesi & histori Claude Code (~/.claude, ~/.claude.json), Codex (~/.codex),
# T3 Code (~/.t3/userdata + data aplikasi), rclone & opencode (~/.config).
# Database SQLite disalin dengan .backup (aman walau kantor sedang menyala).
# Hasil: ~/Kantor-AI-Backup/kantor-ai-<waktu>.tar.gz.enc (+ .sha256) dan ~setup-server.sh di sebelahnya.
# Enkripsi: AES-256 (openssl, PBKDF2 200 rb iterasi). Tanpa sandi, file ini tidak bisa dibuka.
set -euo pipefail
umask 077

PROYEK="$(cd "$(dirname "$0")/.." && pwd)"
WAKTU="$(date +%Y%m%d-%H%M)"
OUT="$HOME/Kantor-AI-Backup"
STAGE="$OUT/.stage-$WAKTU"
FILE="$OUT/kantor-ai-$WAKTU.tar.gz.enc"
mkdir -p "$OUT" && chmod 700 "$OUT"
trap 'rm -rf "$STAGE"' EXIT

if [ -n "${1:-}" ]; then PASSFILE="$1"; else
  read -rsp "Sandi backup: " P1; echo; read -rsp "Ulangi sandi: " P2; echo
  [ "$P1" = "$P2" ] && [ ${#P1} -ge 10 ] || { echo "❌ Sandi tidak sama / kurang dari 10 karakter"; exit 1; }
  PASSFILE="$STAGE.pass"; printf '%s' "$P1" > "$PASSFILE"; trap 'rm -rf "$STAGE" "$PASSFILE"' EXIT
fi

salin() {  # salin <sumber> <tujuan-relatif-di-stage> [exclude...]
  local src="$1" dst="$STAGE/$2"; shift 2
  [ -e "$src" ] || { echo "   (lewati, tidak ada: $src)"; return 0; }
  mkdir -p "$(dirname "$dst")"
  local ex=(--exclude .DS_Store --exclude __pycache__ --exclude node_modules --exclude '*.lock' --exclude 'Singleton*')
  for e in "$@"; do ex+=(--exclude "$e"); done
  local rc=0
  if [ -d "$src" ]; then rsync -a "${ex[@]}" "$src/" "$dst/" || rc=$?; else rsync -a "$src" "$dst" || rc=$?; fi
  # 24 = file hilang saat disalin (sesi yang sedang berjalan); wajar, bukan kegagalan
  [ $rc -eq 0 ] || [ $rc -eq 24 ] || { echo "❌ rsync gagal ($rc): $src"; exit 1; }
  echo "   ✓ $src ($(du -sh "$dst" | cut -f1))"
}

echo "📦 Menyalin ke area sementara…"
salin "$PROYEK" proyek
salin "$HOME/.claude" home/.claude cache shell-snapshots telemetry session-env
salin "$HOME/.claude.json" home/.claude.json
salin "$HOME/.codex" home/.codex packages computer-use cache node_repl tmp .tmp shell_snapshots app-server-control app-server-daemon
salin "$HOME/.t3/userdata" home/.t3/userdata logs secrets/files   # secrets/files = sandi sekali pakai (termasuk sandi backup ini)
salin "$HOME/Library/Application Support/t3code-v2" home/.config/t3code-v2 Cache "Code Cache" GPUCache GPUPersistentCache \
  DawnGraphiteCache DawnWebGPUCache GraphiteDawnCache "Shared Dictionary"
salin "$HOME/.config/rclone" home/.config/rclone
salin "$HOME/.config/opencode" home/.config/opencode

echo "🗄  Snapshot SQLite yang konsisten…"
STAGE_ABS="$STAGE" PROYEK="$PROYEK" python3 - <<'PY'
import os, sqlite3, pathlib
stage = pathlib.Path(os.environ["STAGE_ABS"]); home = pathlib.Path.home(); proyek = pathlib.Path(os.environ["PROYEK"])
peta = {"proyek": proyek, "home/.claude": home/".claude", "home/.codex": home/".codex", "home/.t3/userdata": home/".t3/userdata"}
n = 0
for akar, asal in peta.items():
    for f in (stage/akar).rglob("*"):
        if not f.is_file() or f.name.endswith(("-wal", "-shm", "-journal")):
            continue
        with open(f, "rb") as h:
            if h.read(16) != b"SQLite format 3\x00":
                continue
        src = asal / f.relative_to(stage/akar)
        tmp = f.with_name(f.name + ".snap")
        s = sqlite3.connect(f"file:{src}?mode=ro", uri=True); d = sqlite3.connect(tmp)
        s.backup(d); d.close(); s.close()
        os.replace(tmp, f)
        for ext in ("-wal", "-shm", "-journal"):
            pathlib.Path(str(f) + ext).unlink(missing_ok=True)
        n += 1
print(f"   ✓ {n} database disalin ulang dengan aman")
PY
rm -f "$STAGE/proyek/data/listener.pid"

cat > "$STAGE/ASAL.txt" <<EOF
dibuat=$(date '+%Y-%m-%d %H:%M %Z')
mesin=$(scutil --get ComputerName 2>/dev/null || hostname)
home_asal=$HOME
proyek_asal=$PROYEK
EOF
(cd "$STAGE" && find . -type f | sed 's#^\./##' | sort > MANIFEST.txt)

echo "🔐 Mengemas & mengenkripsi…"
tar -C "$STAGE" -czf - . | openssl enc -aes-256-cbc -pbkdf2 -iter 200000 -salt -pass "file:$PASSFILE" -out "$FILE"
chmod 600 "$FILE"
(cd "$OUT" && shasum -a 256 "$(basename "$FILE")" > "$(basename "$FILE").sha256")
cp "$PROYEK/~setup-server.sh" "$OUT/~setup-server.sh" && chmod +x "$OUT/~setup-server.sh"

echo "🔎 Uji buka kembali…"
openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 -pass "file:$PASSFILE" -in "$FILE" | tar -tzf - > /dev/null
echo "✅ Backup selesai: $FILE ($(du -h "$FILE" | cut -f1), $(wc -l < "$STAGE/MANIFEST.txt" | tr -d ' ') file)"
echo "   Pindahkan 3 file di $OUT ke server, lalu di server: bash ~setup-server.sh"
