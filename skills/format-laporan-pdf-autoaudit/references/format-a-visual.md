# Format A — Visual (identitas + scorecard + chart + tabel detail)

Semua komponen sudah diuji di FlexiblePDF (PR-1423) dan polanya sama dengan laporan CA yang berjalan
(Kencana 719/720, Fusia 654, Syafar 740, Kandara 599). Ganti hanya isi `{{...}}`.

## Aturan HTML (berlaku untuk FlexiblePDF dan CA)

- Semua gaya inline. Dilarang `<style>`, `class`, `<script>`, `<svg>`, `<canvas>`, gambar eksternal.
- **Tidak boleh ada baris kosong di dalam satu blok HTML.** Baris kosong memutus blok dan sisa HTML tercetak sebagai teks.
- Beri satu baris kosong sebelum dan sesudah blok HTML, dan sebelum/sesudah tabel markdown.
- Jangan menulis markdown (`**`, `-`, `|`) di dalam tag HTML. Tebal di dalam HTML pakai `<b>`.
- Escape `&`, `<`, `>` pada data pelanggan yang masuk ke HTML.
- Teks gelap di latar terang atau putih di latar gelap. Hindari warna terang (kuning #FFFF00) di latar putih.

## 1. Strip identitas

```html
<div style="display:flex;flex-wrap:wrap;gap:8px 28px;padding:10px 14px;border:1px solid #E2E8F0;border-radius:10px;background:#F8FAFC;font-size:12px;color:#475569;margin:0 0 14px"><div>Nama Sales<br><b style="color:#0F172A;font-size:13px">{{NAMA_SALES}}</b></div><div>Rentang Tanggal Analisis<br><b style="color:#0F172A;font-size:13px">{{RENTANG_TANGGAL}}</b></div><div>Sumber Data<br><b style="color:#0F172A;font-size:13px">{{SUMBER_DATA}}</b></div></div>
```

Mode CA: tambahkan `# {{JUDUL_LAPORAN}}` di atas strip (PDF CA tidak punya header judul seperti FlexiblePDF).

## 2. Kartu scorecard (4–6 kartu, satu baris)

Gaya utama mengikuti acuan PM (Kencana 719): kartu warna solid dengan gradien.

```html
<div style="display:flex;flex-wrap:nowrap;gap:8px;margin:0 0 14px">
<div style="flex:1 1 0;min-width:0;box-sizing:border-box;padding:12px 8px;border-radius:10px;color:#fff;text-align:center;background-color:{{WARNA}};background-image:radial-gradient(ellipse at 95% 0%, {{WARNA_TERANG}}, transparent 65%)"><div style="font-size:12px;font-weight:700">{{LABEL}}</div><div style="font-size:26px;font-weight:800;line-height:1.2">{{ANGKA}}</div><div style="font-size:10.5px">{{ARTI_SINGKAT}}</div></div>
</div>
```

Ulangi baris `<div style="flex:1 1 0 ...">` per kartu (tanpa baris kosong di antaranya).

| Peran kartu | WARNA | WARNA_TERANG |
|---|---|---|
| Total / netral | #394d9a | #7188dc |
| Biru (Cold, info) | #276bd0 | #51a9ee |
| Teal (Warm, proses) | #078391 | #27b7c3 |
| Oranye (Hot, perhatian) | #b84b20 | #ec943a |
| Hijau (deal, selesai, baik) | #19804c | #5abb69 |
| Merah (belum dibalas, risiko) | #b91c1c | #ef6b6b |

Alternatif kartu lembut (latar terang, angka berwarna; dipakai Fusia 654), cocok untuk laporan response time/kualitas:

```html
<div style="flex:1 1 0;min-width:0;box-sizing:border-box;background:{{LATAR}};border:1px solid {{GARIS}};border-radius:10px;padding:12px 14px"><div style="font-size:12px;color:#4B5563">{{LABEL}}</div><div style="font-size:26px;font-weight:700;color:{{WARNA_ANGKA}};line-height:1.2;margin:4px 0">{{ANGKA}}</div><div style="font-size:11px;color:#6B7280">{{ARTI_SINGKAT}}</div></div>
```

Pasangan LATAR/GARIS/WARNA_ANGKA: netral #F3F4F6/#D1D5DB/#111827 · baik #ECFDF3/#A7F3D0/#15803D ·
perhatian #FFF7ED/#FED7AA/#EA580C · buruk #FEF2F2/#FECACA/#DC2626.

Aturan kartu: label 1–3 kata, angka saja (satuan pendek boleh: "1,4 menit"), arti ≤5 kata. Semua kartu wajib tampil walau 0.
Arti kartu bukan rumus ("Cold + Warm + Hot"), dan tidak ada baris "Cara membaca"/persamaan di bawah kartu.
Cek jumlah kartu = jumlah baris tabel cukup di catatan kerja.

## 3. Chart (pilih satu yang paling menjawab pertanyaan pembaca)

**Bar horizontal** (sebaran per kategori/tahap). Lebar = nilai / nilai terbesar × 100.

```html
<div style="border:1px solid #E2E8F0;border-radius:10px;padding:12px 14px;margin:6px 0 14px;font-size:12px;color:#334155">
<div style="font-weight:700;margin:0 0 8px">{{JUDUL_CHART}}</div>
<div style="display:flex;align-items:center;gap:8px;margin:0 0 6px"><div style="width:110px">{{LABEL}}</div><div style="flex:1;background:#F1F5F9;border-radius:6px;height:14px"><div style="width:{{PERSEN}}%;height:14px;border-radius:6px;background:{{WARNA}}"></div></div><div style="width:28px;text-align:right">{{NILAI}}</div></div>
</div>
```

**Stacked bar 100%** (komposisi, mis. cepat/sedang/lambat). Jumlah lebar = 100.

```html
<div style="display:flex;height:16px;border-radius:99px;overflow:hidden;margin:8px 0 6px"><div style="width:{{P1}}%;background:#19804c"></div><div style="width:{{P2}}%;background:#d97706"></div><div style="width:{{P3}}%;background:#b91c1c"></div></div>
<div style="font-size:11px;color:#475569">Cepat {{N1}} ({{P1_TEKS}}) · Sedang {{N2}} ({{P2_TEKS}}) · Lambat {{N3}} ({{P3_TEKS}})</div>
```

**Funnel**: pakai bar horizontal dengan urutan tahap tetap; lebar = nilai tahap / nilai tahap pertama × 100.

**Donut** (`conic-gradient`) hanya bila 3–5 bagian dan pembaca butuh proporsi; bar horizontal lebih mudah dibaca dan lebih aman.

Jangan pakai chart bila: kategori <3, satu kategori >90%, atau chart hanya mengulang angka kartu.

## 4. Badge status di tabel detail

```html
<span style="background:{{LATAR}};color:{{TEKS}};padding:2px 8px;border-radius:999px;font-weight:700;white-space:nowrap">{{STATUS}}</span>
```

| Makna | LATAR | TEKS |
|---|---|---|
| Hot / mendesak | #FDE7DD | #9A3412 |
| Warm / proses | #D5F2F4 | #115E67 |
| Cold / info | #DCE9FB | #1E40AF |
| Deal / selesai / baik | #DCF3E4 | #166534 |
| Belum dibalas / risiko | #FEE2E2 | #991B1B |
| Netral / batal | #E5E7EB | #374151 |

Tabel detail tetap tabel markdown (lebih hemat token dan dipatuhi model). Kolom baku leads:
`Nama | No WA | Tipe | Status | Ringkasan | Aksi | Target` (Nama dan No WA selalu terpisah). Pakai `<table>` HTML ber-`table-layout:fixed`
dengan lebar kolom persen hanya bila kolom harus dikunci (mis. formulir keuangan).

## 5. Insight bernomor

```html
<ol style="margin:6px 0 10px;padding-left:22px;color:#213449;font-size:12.5px;line-height:1.55">
<li style="margin:0 0 8px"><b>{{JUDUL_KESIMPULAN}}</b> {{BUKTI_DAN_TINDAKAN}}</li>
<li style="margin:0"><b>{{JUDUL_KESIMPULAN}}</b> {{BUKTI_DAN_TINDAKAN}}</li>
</ol>
```

Poin terakhir pakai `margin:0`.

## Urutan lengkap Format A

```
[Mode CA: # Judul Laporan]
Strip identitas
Kartu scorecard
## <Kesimpulan utama sebagai judul>
Chart (opsional)
## Status dan tindak lanjut per kontak
Tabel detail (markdown + badge)
## Insight dan rekomendasi
Daftar bernomor
```

Contoh jadi: `contoh/a-visual/isi.md` (render: landscape A4, 3 halaman).
