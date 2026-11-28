#!/bin/zsh
# Pasang Kantor AI di laptop ini (satu owner, 1–5 bot). Klik dua kali.
# Deteksi hardware → cek aplikasi → Discord ID → jumlah & nama bot (+ link token) → Notion (Assigned By + token).
ROOT="${0:A:h}"
cd "$ROOT" || exit 1
export PATH="/opt/homebrew/bin:$PATH"
[ -s "$HOME/.nvm/nvm.sh" ] && source "$HOME/.nvm/nvm.sh"
if ! command -v python3 >/dev/null 2>&1; then
  echo "❌ Python 3 belum ada. Pasang Homebrew (https://brew.sh) lalu: brew install python"; read -k1 "?Tekan tombol apa saja..."; exit 1
fi
python3 tools/pasang.py "$@"
echo
read -k1 "?Tekan tombol apa saja untuk menutup..."
