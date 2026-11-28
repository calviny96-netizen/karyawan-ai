#!/bin/zsh
# Ambil pembaruan tim dari GitHub: skill inti, ingatan bersama, perbaikan mesin. Klik dua kali.
# Cek dulu apa yang berubah → konfirmasi → tarik → tautkan skill ke semua bot → impor ingatan tim.
# Ingatan pribadi (data/), instansi.json, dan .env TIDAK pernah tersentuh.
ROOT="${0:A:h}"
cd "$ROOT" || exit 1
export PATH="/opt/homebrew/bin:$PATH"
TOKEN=$(grep -E '^GITHUB_TOKEN=' .env 2>/dev/null | cut -d= -f2-)
G=(git)
[ -n "$TOKEN" ] && G=(git -c "http.extraHeader=Authorization: Basic $(printf 'x-access-token:%s' "$TOKEN" | base64 | tr -d "\n")")
BR=$(git rev-parse --abbrev-ref HEAD)

echo "🔎 Cek pembaruan di GitHub ($BR)..."
if ! "${G[@]}" fetch -q origin "$BR"; then
  echo "❌ Tidak bisa mengakses GitHub. Pastikan akunmu punya akses ke repo (atau isi GITHUB_TOKEN di .env)."
  [ -z "$NO_PAUSE" ] && read -k1 "?Tekan tombol apa saja..."; exit 1
fi
N=$(git rev-list --count HEAD..origin/$BR)
if [ "$N" = "0" ]; then
  echo "✅ Sudah versi terbaru. Tidak ada perubahan."
  python3 tools/ingatan_bersama.py impor
  [ -z "$NO_PAUSE" ] && read -k1 "?Tekan tombol apa saja untuk menutup..."; exit 0
fi
echo "📦 Ada $N pembaruan:"
git log --format='   • %s (%an, %ar)' HEAD..origin/$BR
echo; echo "   File yang berubah:"; git diff --stat HEAD..origin/$BR | sed 's/^/   /'
if [ "$1" = "--cek" ]; then exit 0; fi
if [ -z "$YES" ]; then read -r "JWB?Terapkan pembaruan ini? (y/n) "; [ "$JWB" != "y" ] && { echo "Dibatalkan."; exit 0; }; fi

UBAH=$(git diff --name-only HEAD..origin/$BR)
"${G[@]}" pull -q --rebase --autostash origin "$BR" || { echo "❌ Gagal menarik (konflik?). Hubungi admin."; exit 1; }
python3 tools/pasang.py --ulang-agen >/dev/null && echo "🔗 Skill & folder bot diperbarui."
python3 tools/ingatan_bersama.py impor
if echo "$UBAH" | grep -qE '^(discord|memory-mcp)/' && [ -f data/listener.pid ] && kill -0 "$(cat data/listener.pid)" 2>/dev/null; then
  kill "$(cat data/listener.pid)"; nohup python3 discord/listener.py >> data/log/listener.log 2>&1 & echo $! > data/listener.pid
  echo "👂 Pendengar Discord dinyalakan ulang (kode berubah)."
fi
if echo "$UBAH" | grep -qE '^(docker-compose.yml|n8n/)'; then
  python3 tools/n8n_kantor.py >/dev/null && echo "⚙️  Config n8n berubah — jalankan ~nyalakan-kantor.command untuk menerapkan."
fi
echo "✅ Selesai. Sesi bot berikutnya otomatis memakai versi baru."
[ -z "$NO_PAUSE" ] && read -k1 "?Tekan tombol apa saja untuk menutup..."
