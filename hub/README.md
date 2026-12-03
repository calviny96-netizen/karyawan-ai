# Hub kantor: bot yang bekerja di laptop karyawan

Server kantor jadi **kantor pusat**: menerima kartu, membangunkan bot, menyimpan hasil ke Google Drive. Bot laptop
**tidak memakai Discord**: semua percakapan lewat komentar kartu Notion.
Laptop karyawan jadi **meja kerja** bot: AI (akun Claude/ChatGPT karyawan), RAM, dan file kerja dari laptop itu.

Contoh: Faiz menulis To Do untuk **Rusdi - Karyawan AI** → server membangunkan Rusdi **di laptop Faiz** → Rusdi
mengerjakan dengan token Notion-nya sendiri → hasil dititipkan ke server → server menaruhnya di Drive → Rusdi
me-mention Faiz di komentar kartu.

## Kalau laptop mati / tanpa internet
Laptop mengirim tanda "masih hidup" tiap menit. Kalau berhenti lebih dari 5 menit, server (atas nama bot) berkomentar
di kartu dan me-mention ownernya, misalnya:
> @Faiz PR-1500 gagal diproses karena laptop Faiz sedang offline atau tidak tersambung internet. Kartunya aman, nanti
> Rusdi kerjakan otomatis begitu laptop online lagi.

Juga dikabarkan: laptop online lagi (lalu bot langsung dibangunkan), komentar baru yang belum bisa dibalas, bot tidak
bisa dibangunkan (T3 tertutup), kartu To Do yang 15 menit belum dimulai, dan proses yang gagal di laptop (upload, Notion,
dll.). Setiap kabar hanya sekali per kartu per kejadian.

## Admin (di server, sekali per bot)
1. **Sekali saja:** buka alamat publik Hub. Cloudflare Zero Trust → Networks → Tunnels → tunnel server ini →
   Public Hostname → tambah `hub.<domain-kantor>` → Service `HTTP` → `localhost:8790`. Lalu:
   `python3 hub/admin.py url https://hub.<domain-kantor>`. **Sudah dipasang: https://hub.dbautoaudit.stream**
2. CTO membuat **token bot pribadi** Notion untuk bot itu dan memberikannya ke ownernya.
3. `python3 hub/admin.py tambah rusdi --owner faiz` → keluar **kode kantor**. Kirim ke Faiz lewat chat pribadi.

Lainnya: `python3 hub/admin.py daftar` (siapa online), `kode-baru rusdi`, `cabut rusdi`.

## Karyawan (di laptop, sekali)
1. Pasang **T3 Code** dan login akun AI-nya (Claude Code atau Codex).
2. Buka Terminal, jalankan `curl -fsSL https://hub.dbautoaudit.stream/pasang.sh | bash`.
3. Isi **kode kantor** dan **token Notion bot**, lalu tambahkan folder bot di T3 Code dan tempel link webhook-nya.

Memperbarui program: jalankan perintah yang sama lagi.

## Yang ada di mana
| Server | Laptop karyawan |
|---|---|
| Google Drive, penjaga antrean (Discord hanya untuk bot server) | T3 Code, akun AI, folder kerja bot |
| `data/hub.json`: bot laptop, token Notion (untuk kabar offline), webhook T3 | `.env`: token Notion bot, kode kantor, webhook T3 |
| Penjaga: antrean, kabar offline/gagal | `kantor-agen`: detak tiap menit + komentar Notion |


## Konteks kartu dan gambar

Dengan kode kantor bot, kirim `POST /v1/kartu/konteks` dengan `{"record_id":"<UUID>"}` untuk membaca field, notes (termasuk struktur editor), dan riwayat komentar beserta daftar gambar. Panggil `POST /v1/kartu/gambar` dengan `record_id` dan `nama` untuk mengambil byte gambar internal. Tambahkan `komentar_id` untuk gambar di komentar. Hub meminta data saat dibaca memakai token Workspace bot dan tidak menyimpan salinan gambar. Gambar eksternal ditampilkan sebagai URL pada metadata notes.

Dalam alat agen, `tugas_konteks` membaca konteks kartu dan `kartu_gambar` mengembalikan gambar visual ke klien MCP. Gambar komentar hanya tersedia sebelum tanggal kedaluwarsa di Workspace.
