---
name: sqlite-data-whatsapp
description: Merancang dan mengisi database SQLite dari data WhatsApp/AutoAudit dengan pola LOG APPEND atau UPSERT, termasuk skema, kunci unik, evolusi kolom, validasi, dan versi. GUNAKAN setiap kali tugas meminta "buat/susun/update database", "SQLite", "tabel", "append", "upsert", "log chat", "rekap WA ke database", atau Big Data Memory AutoAudit.
---

# Database SQLite dari data WhatsApp

Alat: `python3 "/Users/calvin/Documents/Karyawan AI/tools/wa_sqlite.py"` (tanpa dependensi).

## Pilih pola per tabel (tulis alasannya di ASET.md)
| Pola | Kapan | Kunci |
|---|---|---|
| **Log append** | kejadian tidak pernah berubah: pesan masuk, event status, hasil audit per run | `_rowid` otomatis; pakai `--dedupe-key` (mis. `message_id`) agar impor ulang tidak dobel |
| **Upsert** | entitas yang statusnya diperbarui: kontak/lead, percakapan, ringkasan per sales, master produk | `--key` alami & stabil (mis. `phone`, `chat_id,message_id`, `lead_id`) |
| **Snapshot** | rekap periodik (harian/bulanan) | upsert dengan key `periode,entitas` |

Aturan kunci: gunakan ID dari sumber (message_id, nomor WA format `62…`, ID AutoAudit). Jangan pakai nama
orang sebagai kunci (alias berubah) — simpan alias di tabel terpisah. Waktu: ISO 8601 / epoch UTC, sebutkan zona.

## Alur kerja
1. Cek aset lama: `daftar_aset(klien=...)` → jika ada `db-…` lanjutkan **versi TERBARU** (salin .db, jangan edit v lama).
2. Ambil data (MCP `autoaudit` read endpoint / file dari brief). Normalisasi ke JSON/JSONL per tabel.
3. Rancang `schema.sql` (CREATE TABLE + PRIMARY KEY + INDEX untuk kolom filter) — tulis manual untuk tabel penting;
   `wa_sqlite.py` membuat tabel otomatis bila belum ada dan menambah kolom baru (ALTER ADD COLUMN).
4. Ingest:
   ```bash
   T="/Users/calvin/Documents/Karyawan AI/tools/wa_sqlite.py"
   python3 "$T" ingest --db klien.db --table messages --mode append --dedupe-key message_id --json pesan.jsonl --note PR-12
   python3 "$T" ingest --db klien.db --table leads --mode upsert --key phone --json leads.json --note PR-12
   python3 "$T" inspect --db klien.db
   ```
   Upsert = merge (kolom yang tidak dikirim tetap); `--replace` untuk menimpa penuh. Riwayat di `_ingest_log`.
5. Validasi: hitung baris vs sumber, cek duplikat key, cek NULL di kolom wajib, contoh 5 baris. Tulis hasilnya di ringkasan.
6. `simpan_aset` dua aset: `skema_sqlite` (schema.sql + README pola tiap tabel) dan `database_sqlite` (file .db).
7. Untuk Big Data Memory / CRM Page AutoAudit: ikuti skill `autoaudit-crm-big-data` (tabel wajib ber-PRIMARY KEY,
   format `current_version.content`, Endpoint Edit).

## Jangan
- Menghapus/men-drop tabel klien atau mengubah tipe kunci tanpa `ask_pm`.
- Menyimpan .db hanya di folder kerja — selalu `simpan_aset` + kumpulkan ke Drive.
