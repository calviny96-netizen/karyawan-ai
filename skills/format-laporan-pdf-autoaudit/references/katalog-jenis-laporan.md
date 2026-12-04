# Katalog jenis laporan → format yang terbukti dipakai

Sumber: 43 jadwal Continuous Audit aktif ber-output PDF yang dipelajari 2 Des 2026 (PR-1423).
Angka dalam kurung = schedule_id; prompt dan hasilnya bisa dibaca lewat API (lihat `mode-continuous-audit.md`).

| Jenis laporan | Format | Kartu/ringkasan yang umum | Kolom detail yang umum | Contoh jadwal |
|---|---|---|---|---|
| Leads harian / pipeline (Hot-Warm-Cold) | A | Total, Cold, Warm, Hot, Order/Deal | Nama, No WA, Tipe, Status, Ringkasan, Aksi, Target | Kencana 719, Pink Rabbit 737, Rajajam 646 |
| Funnel mingguan/bulanan | A | Jumlah per tahap + konversi | Nama, No WA, Tahap terakhir, Kebutuhan, Hambatan, Tindak lanjut | Kencana 720, Java Paragon 82, Barokah 653 |
| Cold dan lost / kebocoran funnel | A | Lead terlacak, Hot, Warm, Cold, Lost, Ditinggal sales | Status, Jumlah, Alasan + detail (Nama, No WA) | Syafar 740, Chemtra 697 |
| Response time | A (kartu lembut) atau B | Customer dilayani, Pesan, Rata-rata, % Cepat, Lambat, Belum dibalas | No, Nama, No WA, Pesan, Cepat/Sedang/Lambat/Belum, Rata-rata, Terlama | Fusia 654, Kandara 599, Kencana 741 |
| Chat belum dibalas / follow-up | B | Total chat, Belum dibalas, Sudah dibalas | No, Nama, No WA, Status, Kebutuhan, Chat terakhir, Yang perlu dijawab | Pemindo 563, Sabe 392, Indobolt 696, Relasi Diri 98 |
| Performa / skor QA sales | A | Skor rata-rata, jumlah chat, dimensi terlemah | Agen/Dimensi, Skor, Bukti singkat | ORDO 582, Angonjiwo 658, EMBA 711 |
| Fraud / kepatuhan | B (A bila ≥4 tingkat risiko) | Jumlah indikasi per tingkat | Tanggal, Nama, No WA, Indikasi, Bukti kutipan, Tingkat, Rekomendasi | Rajajam 648, Maxipro 667, Outbreak 628 |
| Komplain / suara pelanggan | B | Jumlah per kategori keluhan | Tanggal, Nama, No WA, Keluhan, Respons CS, Status selesai | Fusia 630, Pemindo 382, Texkleen 288 |
| FAQ / pertanyaan leads | B | Topik terbanyak | Topik, Jumlah, Contoh pertanyaan, Jawaban baku | Midland 615 |
| Kunjungan / operasional grup | B | Jumlah kunjungan/kejadian | Tanggal, Sales, Lokasi/Pelanggan, Hasil | Sabe 511 |
| Keuangan, gaji, kas bon, tagihan, bensin | Formulir (bukan A/B) | Total dicek dua jalur, status aman/perhatian | Daftar master lengkap (semua pegawai/kendaraan walau 0) | Indobolt 3, Indobolt 20, Indobolt 7, Klasik 746, Ens 751 |
| Data untuk mesin (SQLite/pipeline) | Bukan PDF | — | Kolom database | ION 644, Packindo 284 |

## Pola yang paling lama bertahan

- Jadwal tertua yang masih jalan (Indobolt 3 "Gaji Mingguan v7", 33 run; Indobolt 20 "Laporan Bensin") memakai format
  formulir dengan daftar tetap. Bukti bahwa untuk laporan angka, klien menghargai kelengkapan dan cek total.
- Templat terkunci HTML (Kencana 719/720/741, Fusia 654, Syafar 740) paling konsisten: angka cocok, tanpa emoji liar,
  tanpa watermark ganda.
- Format B paling banyak dipakai klien lama, tapi paling sering meleset angkanya bila tanpa aturan rekonsiliasi
  (Crackling 185: ringkasan 82 customer, tabel 112 baris).
