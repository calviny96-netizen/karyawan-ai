# API Kantor AI

[Spesifikasi OpenAPI 3.1](./kantor-ai.openapi.json) mencakup empat operasi Bearer serta operasi sesi untuk komentar, pembuatan record, dan upload. Semua operasi tugas memakai `POST` dengan `Content-Type: application/json`. Respons sukses berbentuk `{ "ok": true, "data": ... }`.

## Siapkan database dan token

1. Pilih database tugas di workspace yang benar. Untuk **TO DO - PROMPT**, pertahankan `Prompt Name` sebagai judul, `ID` otomatis dengan awalan `PR-`, `Due Date` sebagai deadline, dan `Priority` sebagai prioritas. Buat kolom Select **Assignee** dengan opsi `Rina` dan `Budi` jika ingin memakai kedua agen. Kolom `Handled By` yang bertipe Person dapat tetap dipakai oleh tim.
2. Gunakan kolom **Status** dengan opsi `To Do`, `In Progress`, `Butuh Info`, `Review`, dan `Done`. Perbedaan huruf besar-kecil seperti `In progress` diterima. Tambahkan **Link Hasil** (URL) dan **Ringkasan Agen** (Text), atau petakan kolom lain yang sepadan. Simpan deskripsi di isi halaman record.
3. Sebagai admin, buka **Pengaturan → Token layanan**. Buat satu token **Baca tugas** untuk n8n. Buat satu token **Baca dan ubah tugas milik agen** masing-masing untuk Rina dan Budi, lalu pilih nilai Assignee yang sesuai. Untuk database baru, awalan ID otomatis dapat memakai `NT-`.
4. Salin token saat muncul dan simpan di kredensial masing-masing klien. Gunakan `Authorization: Bearer <token>`. Token berlaku sampai dicabut, selama admin penerbit masih aktif dan berhak mengakses database. Token dibatasi ke satu workspace dan database. Database yang terkunci dengan password halaman atau diarsipkan tidak dapat diakses dengan token.

Gunakan alamat HTTPS instalasi sebagai base URL dari Mac kantor. `APP_URL` juga dipakai untuk membuat tautan record dalam respons. `http://localhost:3000` berlaku hanya pada mesin yang menjalankan aplikasi atau memiliki port forward lokal. Uji jaringan dengan `GET /api/health` dari mesin n8n. Polling hanya memerlukan koneksi dari n8n ke Workspace.

## Operasi Bearer

| Endpoint | Body | Isi `data` |
|---|---|---|
| `/api/rpc/databases.schema` | `{ "database": "<UUID-database>" }` | ID, nama, pemetaan peran kolom, tipe kolom, dan opsi beserta ID |
| `/api/rpc/records.list` | Referensi database, filter opsional, `updated_since`, `limit`, `cursor` | `records` dan `next_cursor` |
| `/api/rpc/records.get` | `{ "id": "<UUID-record>" }` | Field tugas, URL, dan `description` dengan `format` (`markdown` atau `plain_text`) serta `text` |
| `/api/rpc/records.update` | `{ "id": "<UUID-record>", "fields": { ... } }` | `id` dan `updated_at` |

`database` menerima UUID, nama persis, atau slug nama, misalnya `to-do-prompt`. UUID database tetap berlaku setelah nama berubah. UUID record tetap sama saat isinya diedit atau urutannya berubah. `task_ref` adalah nilai kolom nomor otomatis dengan awalan saat ini, misalnya `PR-14`. Simpan UUID sebagai kunci integrasi.

Objek `fields` memakai nama kolom saat ini. Opsi Select dan Status dikembalikan sebagai nama. Tanggal mengikuti format native `{ "start": "...", "end": "..." }`, dengan `end` opsional. Skema menandai Relation, Rollup, dan Formula dengan `readable: false`, dan serializer tugas mengembalikan `null` untuk tipe tersebut.

### Polling n8n

```json
{
  "database": "to-do-prompt",
  "filter": { "assignee": ["Rina", "Budi"], "status": ["To Do", "In Progress"] },
  "updated_since": "2026-11-27T08:00:00+07:00",
  "sort": { "field": "updated_at", "dir": "asc" },
  "limit": 50,
  "cursor": null
}
```

- Filter menerima nama opsi atau ID dari skema. Nilai dalam satu filter digabung dengan OR, dan filter Status dan Assignee digabung dengan AND. Filter mencocokkan keadaan record terbaru.
- `updated_since` inklusif dan menerima timestamp ISO 8601 dengan zona waktu. `updated_at` dikembalikan dalam UTC. Urutan tetap `updated_at` lalu UUID secara menaik. Ukuran halaman 1–100, default 50.
- Lanjutkan dengan `next_cursor` dan parameter filter serta `updated_since` yang sama sampai cursor bernilai `null`. Simpan timestamp yang telah diproses setelah siklus berhasil. Gunakan timestamp itu kembali pada siklus berikutnya dan deduplikasi berdasarkan pasangan `id` dan `updated_at`. Jika diperlukan toleransi untuk transaksi yang baru terlihat setelah polling sebelumnya, mundurkan checkpoint beberapa menit dan tetap lakukan deduplikasi.
- Batasnya 60 permintaan per menit kalender UTC per token per proses aplikasi. Jika menerima `429`, tunggu sesuai `Retry-After`. Polling sekali per menit berada dalam batas ini. Saat menyalakan beberapa worker n8n, simpan checkpoint dan hasil deduplikasi secara bersama.

### Laporan agen

```json
{
  "id": "011cf484-c96a-4893-ac09-734d37901a4b",
  "fields": {
    "Status": "Review",
    "Link Hasil": "https://github.com/contoh/repo/pull/42",
    "Ringkasan Agen": "- Endpoint selesai\n- Timestamp memakai ISO 8601"
  }
}
```

Contoh ini berlaku saat tugas sedang `In Progress`. Agen dapat memindahkan `To Do → In Progress` dan `In Progress → Butuh Info` atau `Review`. PM memindahkan tugas ke `Done` lewat aplikasi. Kirim hingga tiga field yang dipetakan dengan nama persis atau ID kolom dari skema. Field yang tidak dikirim tetap tersimpan. Untuk mengosongkan Link Hasil atau Ringkasan Agen, kirim `null`. Ringkasan menerima teks biasa atau daftar hingga lima poin. Kiriman yang mengulang nilai yang sudah tersimpan mengembalikan timestamp yang sama.

Kesalahan Bearer memakai `{ "ok": false, "error": { "code": "...", "message": "..." } }`. Kode umum meliputi `400 invalid_option` atau `invalid_input`, `401 invalid_token`, `403 forbidden`, `404 not_found`, `409 invalid_transition`, dan `429 rate_limited`.

## Operasi tambahan dengan sesi pengguna

- `POST /api/rpc/comments.list` membaca komentar menggunakan `recordId`. `comments.create` menerima `recordId` dan `body` untuk pengguna dengan peran Member atau Admin.
- `POST /api/rpc/records.create` menerima `databaseId` dan `values` yang memakai ID kolom. Sertakan UUID pilihan klien di `id` untuk retry yang idempoten.
- `POST /api/files` menerima multipart field `file` hingga 30 MB untuk PNG, JPEG, GIF, WebP, dan PDF. Gunakan URL hasil upload pada isi halaman record, misalnya melalui editor atau `records.setContent`. Untuk laporan Markdown, gunakan Link Hasil ke lokasi laporan.
- Operasi tambahan ini menggunakan cookie sesi. Alur n8n dan agen pada contoh di atas memakai polling dan Link Hasil.
