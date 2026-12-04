# Anti-pola dari laporan PDF yang sudah berjalan

Setiap poin pernah terjadi di laporan klien (schedule_id dalam kurung). Hindari semuanya.

## Angka
- KPI ditulis sebelum tabel, lalu koreksinya ikut tercetak ("9* … dikoreksi: 8") (646).
- Ringkasan dan tabel beda angka: 82 customer vs 112 baris (185); funnel 11 drop vs 0 di tabel lain (82).
- Kategori di luar daftar tidak masuk hitungan mana pun (61). Sediakan ember "Lainnya".
- Model "merapikan" angka dari chat: 52 keping ditulis 54 (7).
- Funnel tidak monoton karena "mencapai tahap" tidak didefinisikan (697).
- Tanda "±" dan estimasi bila tidak dilarang (628, 658).
- Kolom "Artinya" di tabel ringkasan dan catatan kecil cara penjumlahan ("Cara membaca: 12 = 3 + 4 + …") ikut dicetak.
  PM menilai ini tidak perlu (feedback Faiz, PR-1423 revisi 1). Cek jumlah cukup di catatan kerja.

## Tabel
- 8–11 kolom berisi teks panjang di A4 portrait: sempit, kata patah, model menyingkat header sendiri (646, 562, 511, 615, 136, 61).
- Tabel kosong hanya header tanpa baris (562).
- Baris tabel tanpa header setelah baris kosong (82).
- Kategori ganda di satu sel ("🔵 Cold → 🔴 Hot") walau dilarang (719).
- "Nomor (nomor)" saat nama kosong (658); kolom Nama diisi nomor (667).
- Nama dan nomor digabung dalam satu kolom "Kontak". Standar PM: kolom Nama dan No WA terpisah (PR-1423 revisi 1).
- Satu baris menggabungkan banyak kontak (667).
- Badge/status terlipat di kolom sempit (uji PR-1423). Pakai `white-space:nowrap`.

## Isi dan bahasa
- Periode ditulis mati di prompt sehingga basi (646, 392, 78).
- Templat mingguan dipakai untuk bulanan tanpa ganti label (741).
- Timestamp ISO, ID mention `@1068…`, ID grup, nomor 62 mentah bocor ke laporan (382, 696).
- Draf pesan mengarang harga. Wajib placeholder `[isi harga]` bila datanya tidak ada (480).
- Pesan penutup ("ok", "makasih") dihitung "belum dibalas" (5: 6 dari 13 baris salah).
- Narasi 60 paragraf berpola sama (697). Batasi narasi ke top-N.
- Header beberapa baris tanpa `<br>` menyatu jadi satu paragraf (382).
- Teks kuning #FFFF00 di latar putih (98).

## Format dan sistem
- `**tebal**` di prompt CA jadi miring karena system prompt tersembunyi (61, 382, 573).
- Emoji, watermark, dan tabel "semua kontak" ditambahkan sistem bila templat tidak terkunci (696, 78, 288).
- Chart untuk 3 item atau satu item dominan, tidak bermakna (524).
- Templat berat untuk data tipis: 4 dari 8 bagian "tidak dapat dianalisis" (241).
- Data nihil tapi laporan penuh tetap dicetak, atau kalimat "semua sudah dibalas" saat 0 lead (136, 511).
- Status run "success" padahal isi rusak (573).
