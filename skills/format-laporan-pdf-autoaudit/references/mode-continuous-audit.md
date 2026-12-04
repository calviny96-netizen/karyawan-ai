# Mode Continuous Audit (prompt CA ber-output PDF)

Temuan dari 43 jadwal CA aktif (riset PR-1423, 2 Des 2026). Berlaku saat kamu menulis atau memperbaiki prompt CA
yang hasilnya dirender AutoAudit menjadi PDF.

## Sistem CA punya system prompt tersembunyi

Terlihat dari catatan reasoning model di banyak jadwal. Isinya kurang lebih:
- Tulis Markdown tanpa pagar kode, `##` untuk bagian, tabel untuk angka.
- **Dilarang `**tebal**`**, disuruh pakai `*satu bintang*`, yang di PDF tercetak miring.
- Tambahkan emoji di judul bagian dan 1–2 warna per bagian.
- "Tampilkan semua kontak".
- Watermark penutup "Laporan ini dibuat oleh Auto Audit AI ©2026" (teksnya bisa berbeda per perusahaan).

Akibatnya, kalau prompt tidak tegas: tebal jadi miring, emoji liar muncul, bagian berisi semua kontak ditambahkan
(Indobolt 696, EF Sinergy 78), watermark dobel. Yang terbukti berhasil menetralkan:
- Templat terkunci lengkap ("salin kerangka persis, ganti hanya token, jangan tambah bagian/kolom/pengantar/penutup").
- Tebal ditulis `<b>...</b>`, bukan `**`.
- Kalimat eksplisit: "Tanpa emoji", "Jangan menambah tabel semua kontak", dan "Footer: <teks persis>" atau "Tanpa footer".
Jangan melawan sistem dengan paragraf panjang; cukup templat terkunci + 3 larangan di atas.

## Token `{{...}}` tidak diisi sistem

CA tidak mengganti token apa pun. Model yang mengisinya dari data. Maka setiap token di templat wajib punya aturan
sumber nilai dan cadangannya:
- `{{NAMA_SALES}}` → nama sales/akun di metadata JSON (`salesName`); cadangan: nama akun WA.
- `{{RENTANG_TANGGAL}}` → `_filtered.startDate` s/d `_filtered.endDate`; cadangan: timestamp pesan paling awal dan paling akhir.
- Jangan pernah menulis periode mati ("Juli 2026", "17–18 Oktober") di prompt. Jadwal Sabe 392 dan Rajajam 646 masih
  mencetak bulan lama berminggu-minggu.
- Templat mingguan yang disalin untuk bulanan wajib diganti labelnya (Kencana 741 masih menulis "minggu ini").

## Judul dan nama file

Nama file PDF dibuat sistem: `(23 - 29 November) - <label jadwal> - <nama sales> - <tanggal jam>.pdf`
(WA Official: `<label> - WhatsApp Official_ <akun> - <tanggal jam>.pdf`). Jadi:
- H1 cukup jenis laporan + nama akun. Jangan minta model menulis "nama file" (Rajajam 648 menjadikannya H1).
- Jangan minta model menulis jam pembuatan; model mengarang jamnya (Crackling 185).

## Aturan teknis render

- Output langsung dari `#` judul sampai poin terakhir. Tanpa pagar kode, tanpa kalimat pembuka/penutup.
- Tidak ada baris kosong di dalam blok HTML; tidak ada markdown di dalam tag; tanpa SVG/JS/`<style>`/class.
- Templat HTML yang ditaruh di blok ```html pada prompt bisa terhapus tag-nya saat disimpan (Disbudparpora 524).
  Setelah menyimpan, baca ulang prompt tersimpan dan pastikan HTML masih utuh.
- Prompt produksi harus bersih: tanpa `[cite: 1]`, komentar `// ...`, escape editor `\#`, atau bagian ganda.
  Model bisa memasukkan bagian yang "dikomentari" ke laporan (Legacy 573).
- Panjang prompt ideal 13–25 ribu karakter. Prompt 70 ribu karakter tetap patuh tapi mahal dan output rawan terpotong.

## Volume dan model

- Model flash + ratusan thread + "tampilkan semua kontak" bisa menghasilkan teks rusak walau status run "success"
  (Legacy 573: 33 ribu karakter kata acak). Untuk volume besar: ringkasan + top-N, atau model yang lebih kuat.
- Prompt panjang untuk data tipis membuang biaya dan menghasilkan chart kosong (Barokah 653: 24 ribu karakter untuk 3 lead).
  Sediakan cabang "data sedikit" di prompt.
- Pastikan sumber jadwal cocok dengan prompt: prompt yang membaca grup tidak akan menemukan apa pun bila jadwal hanya
  memakai akun direct (Sabe 511, hasil selalu nihil).

## Verifikasi setelah run pertama (wajib)

1. `getIntegrationContinuousAuditRunDetail` (run_id) → ambil `sales[].history.id`.
2. `listIntegrationAuditalWorkHistoryMessages` (id history) dengan `limit=1` → hanya pesan hasil (hemat; field
   reasoning bisa sangat panjang). Pakai `cursor_id=<id pesan hasil>` + `limit=1` untuk membaca prompt yang dikirim.
3. Cek: angka kartu = jumlah baris, tidak ada token tersisa, tidak ada kategori ganda, panjang wajar, bagian sesuai templat.
4. PDF biner tidak bisa diunduh lewat MCP; untuk melihat tampilan, render isi hasil itu lewat FlexiblePDF atau buka di
   app.autoaudit.id (BrowserOS profil `004akunmeta`).

## Contoh prompt CA yang bisa dijadikan titik awal

Baca prompt aslinya lewat API (run terakhir → history) daripada menyalin dari ingatan:
- Kencana Panelindo 719 "Report Daily Leads" — acuan gaya PM: 5 kartu gradien + tabel 6 kolom + insight `<ol>`.
- Kencana Panelindo 720 "Report Weekly Sales Funnel" — funnel terkunci dengan rumus lebar.
- Fusia 654 "Rekap Response Time Outlet" — identitas Nama Sales/Rentang + kartu lembut + tabel angka.
- Syafar Group 740 "cold dan lost" — kartu + donut + tabel alasan.
- Pemindo 563 — Format B paling rapi (ringkasan + belum/sudah dibalas + prioritas).
- ORDO Apps 582 — aturan khusus PDF: maks 5 kolom, ≤8 kata per sel.
