# Permintaan fitur API Workspace untuk Kantor AI

**Dari:** Calvin · **Untuk:** CTO · **Tanggal:** 29 November 2026

## Ringkasan
Kantor AI ingin memindahkan percakapan kerja bot ke thread komentar kartu Notion. Dengan begitu bot bisa bertanya,
me-mention orang, membuat To Do sendiri, dan menjalankan alur revisi, Done, dan Hold tanpa bergantung pada Discord.

Saat ini token Bearer sudah bisa membaca skema, mendaftar dan membaca kartu, serta mengubah Status, Link Hasil, dan
Ringkasan. Penghalang utamanya: **komentar, pembuatan record, dan upload baru bisa diakses lewat cookie sesi**, belum
lewat token.

Kami **tidak butuh full access**. Yang kami minta hanya fitur di bawah, dengan cakupan sesempit mungkin per bot.

## A. Komentar & mention (wajib)

**1. Komentar lewat token Bearer**
- `comments.list` dan `comments.create` bisa dipanggil dengan token bot.
- Komentar tercatat atas nama user bot (misal "Rina-Karyawan AI"), bukan admin pembuat token.

**2. Mention orang di komentar + notifikasi**
- Ada format mention di `body`, misal `@[user:<uuid>]`.
- Orang yang di-mention mendapat notifikasi (in-app, email, atau push HP).

**3. Daftar user: `users.list`**
- Mengembalikan `id`, nama, username, dan jenis akun (bot atau manusia).
- Dipakai bot untuk mencari UUID orang sebelum me-mention.

**4. Balasan bertingkat & info penulis**
- `parentId` untuk membalas komentar tertentu.
- Setiap komentar membawa `author_id`, `author_type` (bot/manusia), `created_at`, dan `updated_at`.
- Dipakai untuk membedakan feedback owner dari komentar bot lain.

**5. Webhook keluar (atau alternatif polling)**
- Event: `comment.created`, `mention.created`, `record.updated`, dengan tanda tangan HMAC.
- Server Kantor AI satu mesin dengan Workspace, jadi webhook cukup ke `localhost`.
- Alternatif bila webhook belum memungkinkan: `comments.list` per database dengan `updated_since` dan `cursor`
  (satu panggilan per menit untuk semua kartu).

## B. Membuat kartu & alur status (wajib)

**6. `records.create` lewat token Bearer**
- Bot bisa mengisi Prompt Name, isi halaman (brief), Handled By, Assigned By, Priority, Due Date, dan Companies.
- Pembatas: token hanya boleh membuat kartu dengan **Handled By = bot pemilik token**.

**7. Transisi status untuk token agen**

| Dari | Ke | Kapan dipakai |
|---|---|---|
| To Do | In progress | Bot mulai mengerjakan |
| In progress | Request to Check Internal | Hasil dikumpulkan |
| Request to Check Internal | Revision | PM memberi feedback |
| Revision | In progress | Bot mengerjakan revisi |
| Request to Check Internal | Done | PM menyetujui hasil |
| To Do / In progress / Revision / Request to Check Internal | Hold | PM minta ditunda |
| Hold | To Do / In progress | PM minta dilanjutkan |

Opsional: Request to Check Internal → On Check Client, bila tahap klien dipakai.
Bot hanya memindahkan ke Done atau Hold atas perintah eksplisit owner. Bukti perintahnya ditulis sebagai komentar.

**8. Kolom Revisi Internal**
- Bisa ditulis oleh token agen, atau naik otomatis setiap kartu masuk Revision.

**9. Riwayat status mencatat pelakunya**
- History mencatat siapa yang memindahkan status (bot mana), supaya Done dan Hold yang dipindahkan bot tetap bisa
  diaudit.

## C. Cakupan token untuk tim (wajib)

**10. Cakupan token berdasarkan Handled By (person)**
- Saat ini cakupan token berdasarkan kolom Assignee (select). Akibatnya kartu PR-1389 (Handled By Budi) tidak terlihat
  oleh token kami.
- Satu token per anggota tim harus bisa mencakup semua bot miliknya.

**11. Akses terbatas untuk bot tim lain**
- Bot tim lain hanya boleh membaca dan membalas komentar di kartu tempat ia di-mention.
- Bot tidak bisa membaca atau mengubah kartu tim lain secara bebas.

## D. Tambahan (opsional)

**12. Upload & isi halaman lewat Bearer**
- `POST /api/files` dan `records.setContent` bisa dipakai dengan token, supaya PDF hasil kerja langsung menempel di
  kartu.

## Yang tidak perlu diberikan
- Hak admin workspace, kelola anggota, atau ubah skema kolom.
- Menghapus kartu atau komentar.
- Akses ke database selain TO DO - PROMPT.

## Pertanyaan untuk CTO
1. Poin mana yang bisa langsung tersedia, dan mana yang butuh pengembangan?
2. Format mention di `body` yang akan dipakai seperti apa?
3. Webhook atau polling `updated_since`, mana yang lebih memungkinkan lebih dulu?
