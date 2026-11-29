# Kantor AI untuk tim: pasang di laptopmu sendiri

Setiap anggota tim menjalankan Kantor AI di laptopnya sendiri, dengan bot miliknya sendiri. Semua bot bertemu di
**satu server Discord kantor**.

| Yang dipakai | Milik siapa |
|---|---|
| Mesin, skill inti, ingatan bersama tim | Repo GitHub ini, ambil dengan `~pull-github.command` |
| Owner, daftar bot (maks 5), kunci Assigned By | `instansi.json` di laptopmu (tidak di-commit) |
| Token bot, token Notion, webhook T3 | `.env` di laptopmu (tidak di-commit, chmod 600) |
| Ingatan pribadi, hasil kerja, data klien | `data/`, `karyawan/`, `perpustakaan/` di laptopmu (tidak pernah dikirim) |

## Aturan yang dijaga kode
- **Bot hanya patuh pada ownernya.** Listener hanya menerima arahan dan jawaban `Q-<id>` dari Discord ID owner di
  `instansi.json`. Owner lain tidak bisa memberi perintah ke bot-mu.
- **Bot hanya mengerjakan kartu Notion yang _Handled By_ dirinya dan _Assigned By_ pemberi tugas yang dikunci**
  (kolom `Assigned By` atau `Assigned By (Notion)`). Kartu dari orang lain dilewati.
- **Bot antar-tim boleh ngobrol untuk bertanya dan berbagi info, tapi tidak pernah mengeksekusi pekerjaan**
  atas perintah bot lain. Balasan ke bot selalu berjenis `info_bot` dan tanpa lampiran. Pengaman: maksimal 3
  pesan dari bot yang sama per channel per 30 menit, lebih dari itu ditahan (⏸️).
- **Gaya komunikasi dikunci untuk semua bot** (`bersama/aturan-komunikasi.md`): singkat, hasil dulu, tanpa heading/
  backtick/Label: Nilai, bold maks 2, di bawah 35 detik baca. Dipasang ke SOP tiap bot saat pasang/pull-github, dan
  pesan yang melanggar ditolak sebelum terkirim.
- **Done hanya atas keputusan owner** (`bersama/aturan-kartu.md`): bot tidak pernah memindah ke Done sendiri, tapi
  wajib nurut kalau owner bilang oke (Done), hold (Hold), lanjut, atau memberi feedback (langsung revisi).
- **Maksimal 5 bot per laptop.**
- **Token Notion: satu token bot pribadi per bot** (`NOTION_<BOT>_TOKEN`, dari CTO: Pengaturan → Token layanan →
  Token bot pribadi, izin ubah aktif) ditambah satu token **Baca tugas** untuk n8n (`NOTION_N8N_TOKEN`). Komentar
  dan perubahan status tercatat atas nama bot. Done dan Hold wajib bukti perintah owner (komentar owner di kartu
  atau permalink pesan Discord), dikirim otomatis oleh `tugas_putuskan`.
- **Komentar kartu Notion** dipantau tiap menit oleh listener. Bot dibangunkan kalau di-mention, dibalas, atau ada
  komentar di kartunya. Mention memakai UUID (`@[user:<uuid>]`) sehingga penerima dapat notifikasi Workspace.
  Daftar bot semua tim beserta ownernya ada di `bersama/tim-notion.json` (misalnya Rusdi milik Faiz).

## Cara pasang (sekali)
1. Minta admin (Calvin) memberi akses ke repo ini, lalu clone:
   `git clone https://github.com/calviny96-netizen/karyawan-ai.git "Karyawan AI"`.
2. Klik dua kali **`~pasang-kantor.command`**. Wizard akan berjalan berurutan:
   1. **Deteksi hardware** (model, chip, RAM, disk) dan rekomendasi jumlah bot. Kebutuhan RAM: 2 bot 2–4 GB,
      3 bot 4–6 GB, 5 bot 8 GB.
   2. **Cek aplikasi.** Homebrew, Python, Node, Git, Colima, Docker, rclone, Claude Code, Codex, dan T3 Code.
      Yang kurang bisa dipasang otomatis.
   3. **Discord user ID** kamu (Developer Mode → klik kanan nama → Copy User ID).
   4. **Jumlah bot** (1–5).
   5. **Untuk setiap bot:** nama, lalu mesin (Claude Code atau Codex).
      - Halaman Discord Developer Portal terbuka otomatis. Buat aplikasinya, salin Application ID dan token, dan
        nyalakan Message Content Intent.
      - Token dicek langsung, lalu keluar link undangan ke server.
   6. **Username Notion pemberi tugas.** Bot-mu terkunci hanya mengerjakan kartu Assigned By orang ini.
   7. **Token Notion dari CTO:** token Baca tugas untuk n8n, lalu token bot pribadi untuk setiap bot. Semua token
      dicek, lalu username di atas dicocokkan dengan kolom Assigned By.
   8. **Daftarkan bot-mu** di `bersama/tim-notion.json` (nama Workspace, owner, Assigned By) lewat admin, supaya bot
      tim lain mengenalinya sebagai bot.
3. **Kirim link undangan bot ke admin server.** Setelah diterima, jalankan `python3 discord/gabung.py` untuk
   membuat role dan channel `#tugas-<bot>`.
4. **Kalau bot belum punya user Notion** (kolom Handled By), minta CTO membuatkan `<Nama>-Karyawan AI`, lalu jalankan
   `python3 tools/pasang.py --notion`.
5. **T3 Code:** tambah project `karyawan/<bot>` untuk tiap bot dan buat webhook pembangun. Isi `T3_WEBHOOK_<BOT>`
   di `.env`, lalu jalankan `python3 tools/n8n_kantor.py`.
6. **n8n** (setelah kantor menyala): import workflow tim sekali, lalu aktifkan di http://localhost:5678.
   ```bash
   docker cp n8n/antrean-notion.tim.workflow.json kantor-n8n:/tmp/w.json && docker exec kantor-n8n n8n import:workflow --input=/tmp/w.json
   ```
   Workflow ini sama untuk semua anggota; daftar bot dibaca dari `data/n8n.env`.
7. **Google Drive:** jalankan `rclone config`, buat remote `gdrive`, lalu isi `drive_folder` tiap bot di
   `instansi.json`.
8. Klik dua kali **`~nyalakan-kantor.command`**.

## Sehari-hari
| Perintah | Fungsi |
|---|---|
| `~nyalakan-kantor.command` / `~matikan-kantor.command` | Menyalakan atau mematikan Colima, n8n, dan listener |
| `~pull-github.command` | Cek dulu apakah ada pembaruan, tampilkan daftarnya, lalu terapkan setelah dikonfirmasi. Skill tertaut ulang dan ingatan tim diimpor |
| `~kirim-github.command` | (Admin) Kirim skill inti dan ingatan bersama. Selalu dicek `tools/cek_rahasia.py`; ditolak bila ada token |
| `python3 tools/ingatan_bersama.py ekspor --keputusan 3,7` | (Admin) Menandai keputusan yang berlaku untuk seluruh tim |
| `python3 tools/pasang.py --cek` | Cek ulang hardware dan aplikasi |

**Batas laptop:** bot hanya bekerja saat laptop menyala dan tidak sleep. Pesan yang masuk saat laptop mati tidak
hilang; bot memprosesnya saat menyala lagi.
