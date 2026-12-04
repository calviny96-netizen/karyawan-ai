---
name: format-laporan-pdf-autoaudit
description: Dipanggil lewat `/laporan-pdf`. Format baku laporan PDF dari data AutoAudit (chat WhatsApp, leads, funnel, follow-up, response time, fraud, komplain, performa sales). GUNAKAN setiap kali membuat laporan PDF untuk klien/owner, baik dibuat langsung lewat FlexiblePDF maupun ditulis sebagai prompt Continuous Audit yang output-nya PDF. Berisi cek kecocokan wajib sebelum memakai format, dua format baku (A visual = identitas + scorecard HTML + chart + tabel detail; B markdown = identitas + tabel ringkasan angka + tabel detail), aturan angka/tabel/insight, dan pelajaran dari 43 laporan Continuous Audit yang sudah berjalan di ±30 perusahaan.
---

# Format Laporan PDF AutoAudit

Skill ini mengatur BENTUK laporan. Isi analisis tetap mengikuti brief dan prompt audit.
Dipakai bersama `laporan-pdf` (cara render FlexiblePDF) dan `ux-writing-id` (bahasa).
Alat yang disebut di skill ini (`tools/flexpdf.mjs`, `tools/cek_bahasa.py`) ada di folder `tools/` di akar repo kantor
(folder yang berisi `kantor.json`); jalankan dari akar repo atau pakai path lengkapnya.

**Standar kantor (arahan owner 4 Des 2026):** skill ini WAJIB untuk setiap laporan PDF dari data AutoAudit.
Urutannya: skill ini (bentuk) → `laporan-pdf` (render FlexiblePDF) → `ux-writing-id` (bahasa).

Dua cara laporan dibuat:
- **Mode langsung**: kamu sendiri menulis isi lalu render lewat FlexiblePDF (`tools/flexpdf.mjs`).
- **Mode Continuous Audit (CA)**: kamu menulis prompt CA ber-output PDF; AI AutoAudit yang mengisi tiap periode.
  Baca juga `references/mode-continuous-audit.md`, karena sistem CA punya aturan tersembunyi.

## Langkah 1 — Cek kecocokan dulu (wajib, pikir dua kali)

Format baku bukan harga mati. Sebelum menulis apa pun, jawab 5 pertanyaan ini dan tulis jawabannya
di catatan kerja (3–5 baris):

1. **Siapa pembacanya dan keputusan apa yang ia ambil?** Owner/manajer yang ingin tahu "apa yang harus
   dikerjakan hari ini" cocok dengan A/B. Pembaca yang butuh bukti kronologis (investigasi) tidak.
2. **Satuan barisnya apa?** Satu baris = satu kontak/lead/kasus. Kalau satuannya pegawai, kendaraan,
   transaksi, atau dimensi skor, format A/B harus disesuaikan (lihat tabel di bawah).
3. **Berapa volumenya?** Kurang dari 3 baris atau kurang dari 3 kategori: jangan pakai chart. Lebih dari
   ±40 baris: tampilkan yang perlu tindakan (top-N) dan sebut cakupannya di judul tabel
   ("Lead yang perlu tindakan, 9 dari 40"), bukan di catatan bawah tabel.
4. **Angka apa yang benar-benar bisa dihitung dari data?** Kartu KPI hanya untuk angka yang punya bukti.
   Jangan buat kartu yang akan selalu 0 atau ditebak.
5. **Apakah klien sudah punya format yang berjalan?** Cek `daftar_aset(klien)`, laporan sebelumnya, atau
   prompt CA yang aktif (`references/katalog-jenis-laporan.md`). Format yang sudah dipakai klien menang.

| Kondisi | Pakai |
|---|---|
| Laporan berulang untuk manajemen, ≥3 kategori status, angka KPI jelas | **Format A (visual)** |
| Laporan operasional cepat baca, kategori sedikit, atau render tanpa HTML | **Format B (markdown)** |
| Data tipis (<3 baris) atau hasil nihil | Format B ringkas: identitas, satu kalimat kesimpulan, tabel ringkasan, tanpa chart |
| Investigasi, kronologi, bukti chat (mis. dugaan fraud satu sales) | Bukan A/B. Pakai kronologi kejadian + kutipan chat (contoh PR-1409) |
| Keuangan, gaji, kas bon, tagihan, absensi (daftar master) | Format formulir: semua anggota daftar tampil walau 0, total dicek dua jalur, tabel ber-border |
| Usulan, eksplorasi, rekomendasi desain | Struktur dokumen biasa (`laporan-pdf`), tanpa scorecard |
| Data untuk mesin (SQLite, Big Data Memory, pipeline) | Bukan PDF. Pakai skill `sqlite-data-whatsapp` |

Kalau ragu antara A dan B, pilih B. Format yang lebih sederhana lebih jarang salah.
Kalau format yang cocok berbeda dari yang diminta brief, kerjakan sesuai brief tapi tulis sarannya di laporan.

## Langkah 2 — Struktur baku (urutan tetap)

1. **Identitas** (selalu ada, paling atas):
   - Judul Laporan: jenis laporan + nama klien/akun. Mode langsung: judul masuk `spec.title`, bukan `#`.
   - Nama Sales: nama akun/sales + divisi bila ada.
   - Rentang Tanggal Analisis: diambil dari data/filter, tidak pernah ditulis mati. Format `1 Des 2026, 00.00–23.59 WIB`
     (harian) atau `23–29 November 2026 (WIB)` (mingguan/bulanan).
   - Opsional: sumber data dan jumlah chat dibaca.
   - Jangan tulis "Generated on"/jam pembuatan: header FlexiblePDF dan nama file CA sudah mengisinya.
2. **Angka utama**: Format A pakai 4–6 kartu scorecard HTML. Format B pakai tabel ringkasan dua kolom `Angka | Jumlah`
   dengan baris Total. Tanpa kolom "Artinya" dan tanpa catatan kecil yang menjelaskan cara penjumlahan
   ("Cara membaca: 12 = 3 + 4 + …"). Cek jumlahnya cukup di catatan kerja, tidak dicetak.
3. **Chart** (Format A saja, maksimal 1–2): bar horizontal, stacked bar, atau donut dari div/CSS. Judul bagian di atas
   chart berisi kesimpulan ("Dua lead Hot harus disentuh sebelum jam 3 sore"), bukan "Grafik".
4. **Tabel detail**: satu baris per kontak/kasus, diurutkan dari yang paling butuh tindakan.
5. **Insight dan rekomendasi**: maksimal 4 poin bernomor.
6. **Penutup**: tidak perlu. Footer AutoAudit sudah otomatis.

Komponen siap salin: `references/format-a-visual.md` dan `references/format-b-markdown.md`.
Contoh jadi (data rekaan): `contoh/a-visual/` dan `contoh/b-markdown/` (isi.md + spec.json).

## Langkah 3 — Aturan angka (sumber salah terbanyak di laporan yang berjalan)

- Susun dulu daftar induk (semua baris detail), baru hitung kartu/ringkasan dari daftar itu. Jangan menulis KPI duluan.
- Kategori saling lepas: satu baris = tepat satu status. Dilarang "Cold → Hot" atau dua badge di satu sel. Perubahan
  status ceritakan di kolom Ringkasan.
- Cek persamaan yang konkret di catatan kerja: jumlah kategori = total kartu = jumlah baris tabel. Persamaan ini
  TIDAK dicetak di laporan. Kalau tidak cocok, perbaiki tabelnya, jangan menulis koreksi di laporan
  ("9* dikoreksi 8" pernah bocor ke PDF klien).
- Kategori bernilai 0 tetap tampil sebagai 0. Data yang memang tidak ada ditulis "Tidak ada data", bukan 0.
- Angka eksak, tanpa "±" atau "sekitar". Angka dari chat disalin apa adanya; kalau janggal, laporkan selisihnya.
- Funnel kumulatif: tahap 1 ≥ tahap 2 ≥ tahap 3. Definisikan "mencapai tahap" sebelum menghitung.
- Persen dibulatkan 1 desimal, jumlah persen 100 (selisih ditaruh di kategori terbesar).
- Format Indonesia di teks: 1.234; Rp 12.500.000; 12,5%. Di CSS (lebar bar) pakai titik: `width:62.5%`.

## Langkah 4 — Aturan tabel detail

- **Maksimal 7 kolom**, dan paling banyak 2 kolom teks panjang (Ringkasan, Aksi). Kolom angka pendek boleh lebih
  (rekap response time 8–10 kolom angka masih rapi).
- Isi sel pendek: status 1–2 kata, ringkasan ≤20 kata, aksi ≤12 kata. Kalimat panjang pindah ke insight.
- Kolom yang paling sering dipakai klien: Nama · No WA · Status/Tipe (badge) · Kebutuhan · Ringkasan/Bukti ·
  Chat terakhir (tanggal, jam) · Tindak lanjut/Aksi · Target.
- **Nama dan No WA selalu dua kolom terpisah.** Jangan digabung dalam satu sel ("Bu Ratna (0812-…)") dan jangan
  diganti satu kolom "Kontak". Nama diambil dari kontak/percakapan; kalau tidak ada, kolom Nama diisi `—` dan nomornya
  tetap di kolom No WA. Abaikan label iklan dan nama admin yang menempel di nama kontak.
- Nomor HP/WA **selalu tampil lengkap** di semua mode (internal, PM, maupun CA untuk klien), mis. `0812-3456-4410`
  atau `+62 812-3456-7890`. **Dilarang disensor/disamarkan** (`****`) — keputusan owner. Pakai tanda hubung agar
  nomor tidak patah di tengah sel.
- Tanggal manusia: `27 Nov, 19.40`. Jangan tampilkan timestamp ISO, ID chat/grup, atau nama field teknis.
- Badge status pakai `white-space:nowrap` supaya tidak terlipat. Karakter `|` di data diganti `/`.
- Tabel kosong tetap punya satu baris: `| — | — | — | Tidak ada kontak dengan konteks penjualan pada periode ini. | — |`.
- Tanpa catatan meta di bawah tabel atau kartu (cara menghitung, alasan baris disembunyikan, penjelasan kolom).
  Laporan cukup angka, tabel, dan insight.
- Satu temuan = satu baris. Jangan gabung beberapa kontak dalam satu sel.

## Langkah 5 — Insight dan rekomendasi

- Maksimal 4 poin bernomor. Tiap poin: **judul tebal yang berupa kesimpulan**, lalu bukti singkat (angka/nama),
  lalu satu tindakan konkret. Satu paragraf per poin.
- Bahas penanganan admin dan dampaknya ke pelanggan. Jangan menebak motif pelanggan, jangan mengulang isi tabel.
- Data tidak cukup: satu poin "**Observasi terbatas.** …" dengan alasan singkat.

## Langkah 6 — Render dan cek

**Mode langsung** (ikuti `laporan-pdf`):
1. `spec.title` = `<Jenis laporan> — <Klien/Nama Sales>`; `dateStart`/`dateEnd` = rentang data; isi.md tanpa `#`.
   `model` hanya yang diizinkan alat (z-ai/glm-5.3-flash, qwen/qwen3.7-plus, qwen/qwen3.8-omni-flash,
   deepseek/deepseek-v4.1-flash-1017) dan `type` = sumber chat (`Private Chat` / `Group Chat` / `Private & Group Chat`);
   nilai lain ditolak alat (lihat tabel field di `laporan-pdf`).
2. Jalankan `reviewOnly: true`. Format A dengan tabel teks biasanya butuh **landscape**; Format B dengan sel pendek
   cukup portrait. Ikuti saran alat sampai semua `sudah_pas`, lalu ekspor.
3. Lihat SEMUA PNG halaman: kartu satu baris, badge tidak terlipat, tidak ada kata terpotong di tengah ("Penawara n").
4. `python3 tools/cek_bahasa.py isi.md` sampai `ok: true`. Untuk isi.md yang berisi HTML, alat ini ikut menghitung
   atribut `style` sebagai kalimat panjang. Cek teks yang tampil saja:
   `python3 -c "import re,sys;s=open(sys.argv[1]).read();s=re.sub(r'<(br|/div|/li)[^>]*>','\n',s);print(re.sub(r'<[^>]+>',' ',s))" isi.md > /tmp/teks.md && python3 tools/cek_bahasa.py /tmp/teks.md`

**Mode CA**: setelah prompt disimpan, cek prompt tersimpan masih utuh, jalankan sekali, lalu baca hasilnya di history
(lihat `references/mode-continuous-audit.md`). Status run "success" belum tentu isinya layak.

## Checklist sebelum kirim

- [ ] Cek kecocokan (Langkah 1) sudah ditulis dan formatnya memang cocok.
- [ ] Identitas lengkap: judul, nama sales, rentang tanggal dari data.
- [ ] Angka kartu/ringkasan = jumlah baris tabel (dicek di catatan kerja); tidak ada kategori ganda; 0 tetap tampil.
- [ ] Tabel ringkasan tanpa kolom "Artinya"; tidak ada catatan kecil soal cara penjumlahan.
- [ ] Tabel detail punya kolom Nama dan No WA terpisah; nomor tampil lengkap (tidak disensor).
- [ ] Tabel ≤7 kolom (kecuali kolom angka pendek), sel ringkas, tidak ada kata patah.
- [ ] Insight ≤4 poin, tiap poin ada tindakan.
- [ ] Tidak ada token `{{...}}` tersisa, tidak ada ISO timestamp, ID teknis, atau "±".
- [ ] Bahasa lolos `cek_bahasa.py`; preview semua halaman sudah dilihat.

Pelajaran lengkap dan contoh jadwal CA yang dipelajari: `references/anti-pola.md` dan `references/katalog-jenis-laporan.md`.
