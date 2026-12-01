---
name: audit-kinerja-whatsapp-cabang
description: Struktur audit chat pribadi lintas cabang untuk pengingat langganan, prospek, respons CS, keluhan, dan iklan.
---

# Audit kinerja WhatsApp lintas cabang

Gunakan untuk laporan pengingat langganan, prospek, respons, keluhan, dan iklan. Ikuti brief setiap kartu untuk periode dan format. Struktur berasal dari PR-1404.

1. Konfirmasi perusahaan dan pemetaan nomor ke cabang. Pakai seluruh riwayat chat pribadi yang tersedia. Gunakan timestamp JSON chat pribadi untuk periode chat, dan terapkan batas yang dikonfirmasi pemilik laporan. Gunakan spreadsheet sebagai sumber data member atau bukti transaksi. Cantumkan tanggal terawal dan terakhir tiap cabang, batas data dan perbedaan cakupan. Jelaskan bisnis dan alur yang terlihat.
2. Pengingat langganan: baca sumber tagihan tanpa mengubahnya. Cocokkan nomor per cabang, tanggal akhir paket dan waktu pesan pengingat yang relevan. Buat PDF historis per cabang untuk 14 hari terakhir, PDF mendatang per cabang untuk 14 hari berikutnya, dan PDF perbandingan historis. Ringkasan mencakup persentase, jumlah dengan/tanpa pengingat dan rata-rata H- historis. Tabel berisi nama, nomor, akhir paket dan tanggal pengingat. Pisahkan temuan setelah tenggat dan batas cakupan sumber.
3. Prospek: buat PDF gabungan dan per cabang. Tampilkan total, jumlah tiap status, penjualan terkonfirmasi, dan perbandingan cabang. Per cabang, tambahkan tabel nama, nomor, status dan alasan. Definisikan prospek, satuan hitung, status dan bukti penjualan sebelum menghitung.
4. Respons CS: buat PDF gabungan dan per cabang. Hitung respons pertama dan rata-rata seluruh ronde balasan. Jelaskan waktu kalender atau jam layanan, cakupan chat, balasan bot, dan perlakuan percakapan tanpa respons. Per cabang, tampilkan nama, nomor, waktu respons dan kualitas Excellent, Good, atau Need improvement berdasarkan bukti percakapan. Gabungan memuat jumlah prospek, perbandingan dan rekomendasi.
5. Keluhan: buat PDF per cabang dengan ringkasan jumlah dan tabel keluhan atau ketidakpuasan, nomor pelapor, kronologi, bukti chat lengkap dalam rangkaian yang relevan, respons CS, dan penyelesaian yang diketahui.
6. Iklan: kelompokkan template dari pesan masuk pertama yang terlihat, cek metadata atribusi bila tersedia, lalu hitung volume prospek dan progres hingga penjualan per template. Nyatakan ukuran yang dipakai memilih performa terbaik. Gunakan ROAS atau biaya per prospek hanya dengan pembelanjaan dan atribusi yang memadai.
7. Gunakan FlexiblePDF dan cek semua halaman. Kelompokkan folder hasil berdasarkan nomor tugas, lalu cabang dan gabungan. Nomor lengkap mengikuti aturan laporan internal yang berlaku.

## Format laporan sesuai PR-1404

- Tulis tanggal lengkap, seperti 12 November 2026. Pakai kartu pastel dan satu tabel detail dengan kolom No. yang berlanjut saat pindah halaman. Gunakan label kategori pastel dengan latar membulat tanpa segitiga. Hindari istilah teknis yang tidak diperlukan pembaca.
- Untuk pengingat, gunakan Tidak diingatkan jika tidak ada bukti sebelum tenggat, termasuk nomor tanpa padanan chat. Sebut keterbatasan cakupan di catatan. Lampirkan tangkapan layar BrowserOS neo dan jelaskan bahwa tangkapan layar menunjukkan sampel pencarian.
- Untuk prospek, susun tabel ringkasan dari Lead masuk, Tanya informasi atau pricelist, Trial, Visit, dan Pendaftaran hingga Closing. Tampilkan Batal terpisah. Pakai warna berbeda pada setiap status. Ringkas pertanyaan atau topik terakhir di keterangan.
- Warnai respons pertama hijau di bawah 10 menit, oranye pada 10–30 menit, dan merah di atas 30 menit. Tampilkan kualitas sebagai label kategori.
- Gunakan heading H3 dan garis pemisah pada tiap kasus di bagian bukti chat. Tulis pesan relevan secara utuh dalam urutan asli dengan waktu dan peran pengirim. Jika keluhan diteruskan, isi nomor pelapor hanya bila sumber mengonfirmasinya. Warnai merah perkembangan yang belum selesai.
- Satukan template berulang dan kandidat tunggal dalam satu tabel iklan. Untuk laporan EIF, gunakan jumlah kemunculan dan hilangkan kolom Status.

- Bedakan periode jatuh tempo dari periode bukti chat. Untuk koreksi cuplikan di luar periode, tampilkan rangkaian lengkap dalam klarifikasi di luar hitungan.
- Untuk kursus, keluhan memerlukan ketidakpuasan atau gangguan layanan yang konkret. Pertanyaan jadwal, harga, rencana bayar, dan koordinasi izin rutin tidak dihitung.
