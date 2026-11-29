# Karyawan AI — Tahap 1: Ingatan Kantor

> 👥 **Pasang di laptop anggota tim:** baca [PANDUAN-TIM.md](PANDUAN-TIM.md) (satu owner, 1–5 bot per laptop, satu server Discord bersama).

Agen coding yang **ingat pekerjaannya** dan **tidak bertanya ulang** ke PM.

```
Karyawan AI/
├── memory-mcp/            Server ingatan (Python standar, tanpa dependensi)
│   ├── memory_core.py     SQLite + FTS5: tugas, tanya-jawab PM, keputusan, pelajaran, profil PM
│   ├── server.py          MCP stdio server (dipakai Claude Code / Codex)
│   ├── cli.py             Hook auto-konteks + perintah admin PM
│   └── test_scenario.py   Uji "tidak bertanya ulang"
├── data/office.db         Database ingatan (dibuat otomatis, dipakai bersama semua agen)
├── karyawan/
│   ├── rina/              Claude Code: CLAUDE.md (SOP), .mcp.json, .claude/settings.json (hook)
│   └── budi/              Codex: AGENTS.md (disiapkan untuk tahap 2)
└── shared-deliverables/   Hasil kerja final
```

## Cara kerja
1. **Hook `UserPromptSubmit`**: setiap pesan ke Rina otomatis diberi blok "📋 KONTEKS DARI INGATAN"
   (tugas mirip + file/commit, jawaban PM, keputusan, pelajaran, preferensi PM).
2. **`ask_pm`** adalah satu-satunya jalan bertanya. Pertanyaan yang mirip dengan jawaban lama ditolak
   dan jawaban lama dikembalikan (`SUDAH_DIJAWAB`).
3. **Keputusan bisa diganti** (`supersedes_id`): yang lama tidak dihapus, hanya tidak dipakai lagi.

## Perintah PM
```bash
python3 memory-mcp/cli.py pending            # pertanyaan agen yang menunggu jawaban
python3 memory-mcp/cli.py answer 3 "..."     # jawab Q-3 dari terminal
python3 memory-mcp/cli.py pref ukuran_pr "kecil, wajib test"
python3 memory-mcp/cli.py show               # ringkasan ingatan
python3 memory-mcp/cli.py context "teks"     # lihat konteks yang akan diterima agen
python3 memory-mcp/test_scenario.py          # uji otomatis
```

## Pemakaian
Buka folder `karyawan/rina` sebagai project di T3 Code (atau jalankan `claude` di sana sekali dan
setujui *trust dialog* agar izin di `.claude/settings.json` aktif).

## Budi (Codex)
- `karyawan/budi/.codex/config.toml`: MCP `memory` + hook `UserPromptSubmit` (auto-konteks).
- Folder sudah di-*trust* untuk Codex. Hook Codex perlu disetujui sekali: jalankan `codex` di
  `karyawan/budi`, ketik `/hooks`, lalu *trust* hook "Membaca ingatan kantor".
- Catatan: Codex tidak meneruskan env shell ke MCP server. Untuk DB lain, pakai
  `-c 'mcp_servers.memory.env.KARYAWAN_DB="..."'`.

## Konsolidasi malam
`karyawan/rina/KONSOLIDASI.md`: Rina merapikan ingatan (jawaban PM → keputusan, keputusan yang
bentrok, preferensi PM, pelajaran) dan menulis `data/jurnal/<tanggal>.md`.
Dijalankan oleh scheduled task T3 dengan prompt: *"Jalankan SOP di KONSOLIDASI.md."*

## Infrastruktur (Colima + n8n)
- Docker open source via **Colima** (`brew install colima docker docker-compose`), VM 2 CPU / 2 GB.
- `docker-compose.yml`: n8n 2.49.7 di http://localhost:5678 (hanya lokal), data di `data/n8n/`.
- Klik dua kali `~nyalakan-kantor.command` / `~matikan-kantor.command`.

## Discord
- Server "Calvin Young's server": bot **Rina** & **Budi**, role **@CEO** (pemilik server).
- Kategori 🏢 KANTOR AI: #pengumuman #tugas-rina #tugas-budi #tanya-pm #diskusi-tim #laporan;
  ⚙️ SISTEM: #log-bot. ID tersimpan di `data/discord.json`.
- Token bot di `.env` (izin 600, jangan dibagikan).
- `python3 discord/setup_server.py` → buat ulang/lengkapi struktur (aman diulang).
- `python3 discord/send.py rina tanya-pm "Halo {CEO}"` → kirim pesan sebagai bot.
- **Alur tanya PM**: `ask_pm` → pesan `❓ [Q-id]` di #tanya-pm (mention @CEO) →
  PM **reply** pesan itu (atau tulis `Q-id: jawaban`) → `discord/listener.py` menyimpan jawaban
  (✅ + balasan konfirmasi). Listener ikut dinyalakan/dimatikan oleh tombol `~nyalakan/~matikan-kantor`.
  Hanya DB asli (`data/office.db`) yang mengirim ke Discord; DB tes tidak.

## Tahap 3: Notion → n8n → agen → Google Drive
```
PM buat kartu (To Do, Assigned By Devina, Handled By Rina/Budi) di TO DO - PROMPT
 → n8n "Kantor AI — Antrean Notion" (tiap 1 menit, token baca)
     ├─ tugas baru → umumkan di #pengumuman
     └─ agen punya To Do (segera / diingatkan tiap 45 menit) → webhook T3 → thread baru di project rina/budi
 → agen: tugas_ambil (High dulu) → In progress + folder Drive <ID> + Pengumpulan Hasil → kerjakan
 → tugas_kumpulkan → upload ke Drive (+ RINGKASAN.md) → status Request to Check Internal
 → PM cek → Done (hanya PM)
n8n juga mengabarkan SETIAP perpindahan status di #laporan (RCI/Hold/Done me-mention @CEO).
```
- Konfigurasi: `kantor.json` (URL, database, nama kolom, folder induk Drive). Rahasia di `.env`:
  `NOTION_RINA_TOKEN` / `NOTION_BUDI_TOKEN` (token bot pribadi, untuk tugas, komentar, dan status), `NOTION_N8N_TOKEN` (Baca tugas, untuk n8n), `T3_WEBHOOK_RINA/BUDI`. Token bersama lama `NOTION_TOKEN` sudah dicabut.
- Kode: `memory-mcp/kantor.py` (tool MCP `tugas_antrean/ambil/kumpulkan/butuh_info`),
  workflow `n8n/antrean-notion.workflow.json`. Drive lewat `rclone` (remote `gdrive`).
- Pertanyaan memblokir → Discord #tanya-pm; tugas dilewati sampai dijawab. Begitu PM membalas,
  listener membangunkan agen lewat webhook T3 untuk melanjutkan.
- Transisi token: To Do → In progress → Hold / Request to Check Internal → Done. Kode agen menolak Done.
- Hold tidak bisa kembali ke In progress lewat token: setelah menjawab, PM memindah kartu ke To Do.
- Uji: `python3 memory-mcp/test_kantor.py` (server Notion tiruan + Drive lokal).

## Tahap 4: peran prompt engineer AutoAudit + kerja berkelanjutan
- **MCP** (Rina: scope lokal Claude Code; Budi: `.codex/config.toml`), login OAuth sudah dilakukan:
  `autoaudit` (https://app.autoaudit.id/mcp), `n8n` (https://workflow.ordoagentic.ai/mcp-server/http),
  `browseros-neo` (global, profil `004akunmeta` untuk melihat UI). Login ulang: `claude mcp login <nama>` (di
  `karyawan/rina`, butuh terminal) / `codex mcp login <nama>` (di `karyawan/budi`).
- **Skill bersama** `skills/` (git): `kantor-prompt-engineer`, `sqlite-data-whatsapp`, `laporan-pdf` + skill yang
  dibuat agen lewat tool `simpan_skill`. Ditautkan ke `rina/.claude/skills` dan `budi/.agents/skills`
  (Budi juga ditautkan ke skill AutoAudit hasil sinkron claude.ai).
- **Perpustakaan aset** `perpustakaan/<klien>/<aset>/vN` (git) via tool `simpan_aset`; terdaftar di ingatan
  sehingga tugas lanjutan menemukannya dari kata kunci (`aset_terkait` di konteks).
- **Alat**: `tools/wa_sqlite.py` (ingest SQLite append/upsert + `_ingest_log`), `tools/flexpdf.mjs` (PDF wajib via https://flexible-pdf.autoaudit.id/, isi field dari spec.json). `tools/html2pdf.sh` tidak dipakai untuk laporan.
- Arahan PM: jawaban → `record_answer`, aturan → `record_decision`, koreksi → `record_lesson`,
  selera → `set_pm_preference`, prosedur → `simpan_skill`.
