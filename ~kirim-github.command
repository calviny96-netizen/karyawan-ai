#!/bin/zsh
# (ADMIN) Kirim skill inti, ingatan bersama, dan perbaikan mesin ke GitHub tim. Klik dua kali.
# Selalu diperiksa dulu oleh tools/cek_rahasia.py — commit ditolak bila ada token/rahasia.
ROOT="${0:A:h}"
cd "$ROOT" || exit 1
export PATH="/opt/homebrew/bin:$PATH"
TOKEN=$(grep -E '^GITHUB_TOKEN=' .env 2>/dev/null | cut -d= -f2-)
G=(git)
[ -n "$TOKEN" ] && G=(git -c "http.extraHeader=Authorization: Basic $(printf 'x-access-token:%s' "$TOKEN" | base64 | tr -d "\n")")
BR=$(git rev-parse --abbrev-ref HEAD)

git add -A
if git diff --cached --quiet; then
  echo "Tidak ada perubahan lokal untuk dikirim."
else
  git status --short | sed 's/^/   /'
  python3 tools/cek_rahasia.py || { git reset -q; echo "Perbaiki dulu, lalu jalankan lagi."; [ -z "$NO_PAUSE" ] && read -k1 "?..."; exit 1; }
  MSG="$1"; [ -z "$MSG" ] && read -r "MSG?Pesan perubahan (mis. 'skill ux-writing-id: aturan tombol'): "
  git -c user.name="${GIT_NAMA:-Kantor AI}" -c user.email="${GIT_EMAIL:-kantor-ai@users.noreply.github.com}" commit -qm "${MSG:-pembaruan kantor}"
fi
"${G[@]}" push -q origin "$BR" && echo "✅ Terkirim. Tim tinggal klik ~pull-github.command." || echo "❌ Push gagal (akses/konflik). Coba ~pull-github.command dulu."
[ -z "$NO_PAUSE" ] && read -k1 "?Tekan tombol apa saja untuk menutup..."
