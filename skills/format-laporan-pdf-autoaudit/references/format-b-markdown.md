# Format B — Markdown (identitas + tabel ringkasan angka + tabel detail)

Pola paling banyak dipakai klien lama (Pemindo 563, Puding 141, Crackling 185, Midland 136, Sabe 392).
Dipakai bila render tanpa HTML, kategori sedikit, atau laporan operasional yang dibaca cepat.
Warna boleh lewat `<span style="color:...">` hanya di kolom status.

## Kerangka

```markdown
Nama Sales: **{{NAMA_SALES}}**<br>
Rentang Tanggal Analisis: **{{RENTANG_TANGGAL}}**<br>
Sumber data: {{SUMBER_DATA}}

## {{KESIMPULAN_UTAMA}}

| Angka | Jumlah |
| --- | ---: |
| {{METRIK_1}} | {{N1}} |
| {{METRIK_2}} | {{N2}} |
| {{METRIK_3}} | {{N3}} |
| **Total** | **{{TOTAL}}** |

## Detail {{SATUAN}} per kontak

| No | Nama | No WA | Status | Kebutuhan | Chat terakhir | Tindak lanjut |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | {{NAMA}} | {{NO_WA}} | <span style="color:{{WARNA}};font-weight:700">{{STATUS}}</span> | {{KEBUTUHAN}} | {{TGL_JAM}} | {{AKSI}} |

## Prioritas {{PERIODE_BERIKUTNYA}}

1. **{{JUDUL_KESIMPULAN}}** {{BUKTI_DAN_TINDAKAN}}
2. **{{JUDUL_KESIMPULAN}}** {{BUKTI_DAN_TINDAKAN}}
```

Mode CA: tambahkan `# {{JUDUL_LAPORAN}}` di baris pertama dan ganti `**...**` dengan `<b>...</b>`
(sistem CA melarang `**`, lihat `mode-continuous-audit.md`).

## Aturan

- Baris identitas dipisah `<br>` (tanpa itu tiga baris menyatu jadi satu paragraf di PDF).
- Tabel ringkasan dua kolom (Angka, Jumlah), 3–6 baris, selalu ada baris Total. Tanpa kolom "Artinya" dan tanpa
  catatan cara penjumlahan. Cek Total = jumlah baris tabel detail di catatan kerja saja.
- Tabel detail: Nama dan No WA selalu dua kolom terpisah. Nama tidak ada → `—`.
- Kalau ada beberapa kelompok status yang tindakannya berbeda (mis. Belum dibalas vs Sudah dibalas), boleh dipecah
  jadi beberapa tabel detail dengan kolom yang disesuaikan. Urutan tabel: yang perlu tindakan dulu.
- Warna status (teks): merah #B91C1C perlu tindakan, hijau #15803D selesai/deal, biru #1D4ED8 proses, abu #4B5563 netral.
- Kontak yang tidak butuh tindakan boleh disembunyikan bila banyak. Sebut cakupannya di judul tabel
  ("Lead yang perlu tindakan, 9 dari 18"), jangan lewat catatan di bawah tabel.
- Data nihil: identitas + satu kalimat ("Tidak ada lead baru pada 1 Des 2026.") + tabel ringkasan berisi 0. Jangan
  mencetak bagian lain yang kosong.

## Kolom detail per jenis laporan

| Jenis | Kolom (≤7) |
|---|---|
| Chat belum dibalas | No · Nama · No WA · Status · Kebutuhan · Chat terakhir · Yang perlu dijawab |
| Follow-up leads | No · Nama · No WA · Status · Kebutuhan · Chat terakhir · Tindak lanjut |
| Fraud / kepatuhan | No · Tanggal · Nama · No WA · Indikasi · Bukti (kutipan ≤15 kata) · Tingkat |
| Komplain | No · Tanggal · Nama · No WA · Keluhan · Respons CS · Status selesai |
| Response time | No · Nama · No WA · Pesan · Cepat · Lambat · Belum dibalas · Rata-rata (kolom angka, boleh 8–10) |

Contoh jadi: `contoh/b-markdown/isi.md` (render: A4, 2 halaman).
