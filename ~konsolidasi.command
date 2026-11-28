#!/bin/zsh
# Konsolidasi malam ingatan kantor — klik dua kali untuk menjalankan.
# Agen Claude Code pertama membaca aktivitas 24 jam terakhir, merapikan ingatan,
# lalu menulis jurnal di data/jurnal/<tanggal>.md.

ROOT="${0:A:h}"
# Agen Claude Code pertama di instansi.json yang mengerjakan konsolidasi (di laptop Calvin: Rina).
AGEN=$(python3 -c "import sys; sys.path.insert(0,'$ROOT/memory-mcp'); import instansi; print(next((a['slug'] for a in instansi.agen() if a.get('runtime')=='claude'), ''))")
[ -z "$AGEN" ] && { echo "❌ Konsolidasi butuh minimal 1 bot Claude Code."; exit 1; }
cd "$ROOT/karyawan/$AGEN" || exit 1

# Pastikan CLI claude ditemukan (dipasang lewat nvm).
if ! command -v claude >/dev/null 2>&1; then
  [ -s "$HOME/.nvm/nvm.sh" ] && source "$HOME/.nvm/nvm.sh"
fi
if ! command -v claude >/dev/null 2>&1; then
  echo "❌ CLI 'claude' tidak ditemukan."; read -k1 "?Tekan tombol apa saja untuk menutup..."; exit 1
fi

TODAY=$(date +%Y-%m-%d)
mkdir -p "$ROOT/data/jurnal" "$ROOT/data/log"
LOG="$ROOT/data/log/konsolidasi-$TODAY.log"

echo "🌙 Konsolidasi ingatan kantor — $TODAY"
echo "   (memakai kuota Claude kamu, biasanya 1–3 menit)"
echo

claude -p \
  --model sonnet \
  --add-dir "$ROOT/data" \
  --allowedTools "mcp__memory" "Read" "Write" "Edit" "Bash(mkdir:*)" \
  -- "Jalankan SOP di KONSOLIDASI.md untuk tanggal $TODAY. Tulis jurnal ke $ROOT/data/jurnal/$TODAY.md." \
  </dev/null 2>&1 | tee "$LOG"

echo
JURNAL="$ROOT/data/jurnal/$TODAY.md"
if [ -f "$JURNAL" ]; then
  echo "✅ Selesai. Jurnal: $JURNAL"
  [ -z "$NO_PAUSE" ] && open "$JURNAL"
else
  echo "⚠️  Jurnal tidak terbentuk. Lihat log: $LOG"
fi

[ -z "$NO_PAUSE" ] && read -k1 "?Tekan tombol apa saja untuk menutup..."
