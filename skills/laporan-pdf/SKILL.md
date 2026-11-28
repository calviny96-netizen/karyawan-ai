---
name: laporan-pdf
description: WAJIB untuk setiap laporan PDF (report klien, rekap, usulan, audit) — PDF selalu dibuat dengan FlexiblePDF AutoAudit (https://flexible-pdf.autoaudit.id/) lewat alat tools/flexpdf.mjs. Menjelaskan arti & cara mengisi setiap field (judul, generated on, model, periode, type, tokens, konten markdown, font, kertas, margin, footer, logo) dan aturan menulis markdown agar PDF rapi.
---

# Laporan PDF — wajib via FlexiblePDF

**Aturan PM (27 Nov 2026):** semua PDF dibuat dengan **https://flexible-pdf.autoaudit.id/** (template resmi
AutoAudit: logo, header judul, kartu info Model/Tokens/Tanggal/Type, footer). **Jangan** membuat PDF dari HTML
sendiri / html2pdf / reportlab — hasilnya tidak standar.

## Cara pakai (otomatis, ±5 detik)
1. Tulis isi laporan sebagai **Markdown** → `isi.md` (lihat aturan di bawah).
2. Buat `spec.json` (contoh: `node "/Users/calvin/Documents/Karyawan AI/tools/flexpdf.mjs" --contoh`):
```json
{
  "output": "/abs/path/PR-1386-laporan-sales.pdf",
  "preview": "/abs/path/PR-1386-hal1.png",
  "title": "Usulan Laporan & Dashboard — Sempoa SIP",
  "generatedAt": "2026-11-27T10:00",
  "model": "anthropic/claude-sonnet-5.5",
  "dateStart": "2026-11-25", "dateEnd": "2026-11-27",
  "type": "Internal",
  "tokens": null,
  "markdownFile": "isi.md",
  "font": "Inter", "fontSize": 10.5,
  "paper": "A4", "orientation": "portrait", "autoOrientation": true,
  "margin": 1.5,
  "footer": true,
  "logo": null
}
```
3. **REVIEW LAYOUT dulu (wajib bila ada tabel):** jalankan dengan `"reviewOnly": true`
   `node "/Users/calvin/Documents/Karyawan AI/tools/flexpdf.mjs" spec.json`
   → per tabel: `kolom`, `lebar_dibutuhkan_cm` vs `lebar_tersedia_cm`, `baris_teks_maks_per_sel`, `saran`
   (`portrait` / `landscape` / `custom` / `sudah_pas`) + `saran_pageOverrides`, dan PNG **semua halaman**.
   Lihat sekilas preview halaman yang bertabel lalu putuskan:
   - Tabel muat & sel ≤3 baris → **portrait**.
   - Kolom banyak / teks terlipat >3 baris / `melebar` → **landscape** untuk halaman itu.
   - Butuh lebih lebar dari A4 landscape (±26,7 cm isi) → **ukuran custom** (mis. 42×21 cm) — boleh, PM mengizinkan.
   - Lebih rapi lagi: pindahkan tabel lebar ke bagian `##` sendiri, singkat isi sel, atau pecah jadi 2 tabel.
   Salin `saran_pageOverrides` ke `spec.pageOverrides` (atau set `orientation`/`paper`+`paperW`/`paperH` global),
   jalankan review lagi sampai semua `sudah_pas`/`portrait`.
4. **Export:** set `"reviewOnly": false` → jalankan lagi → PDF + preview. `halaman_melebar` harus `[]`.
5. **Cek visual** preview (baca PNG-nya). Jika ada yang terpotong/berantakan → perbaiki, ulangi.
6. Kumpulkan PDF (+ `isi.md` + `spec.json`) via `tugas_kumpulkan`; simpan `isi.md`+`spec.json` sebagai aset `template_pdf`
   dan PDF sebagai `laporan_pdf` (`simpan_aset`) agar laporan periode berikutnya memakai format yang sama.

## Arti & cara mengisi setiap field
| Field di situs | Kunci spec | Isi |
|---|---|---|
| Logo dokumen | `logo` | `null` = logo AutoAudit bawaan (default, pakai ini). Path PNG/JPG/SVG hanya jika brief meminta logo klien. |
| Footer "Laporan ini dibuat oleh Auto Audit AI" | `footer` | `true` untuk laporan ke klien/owner; `false` hanya bila brief minta tanpa branding. |
| Judul Dokumen | `title` | `<Jenis laporan> — <Klien>` (+ cabang/sales bila spesifik). Jadi juga nama file. Contoh: `Rekap Lead Mingguan — Sempoa SIP Cabang Bekasi`. |
| Generated On | `generatedAt` | Waktu laporan dibuat (WIB), format `YYYY-MM-DDTHH:MM`. Default: sekarang. |
| Model Used | `model` | ID OpenRouter model yang menganalisis: Rina → `anthropic/claude-sonnet-5.5`, Budi → `openai/gpt-6.2-sol`. Bila laporan merangkum hasil AI AutoAudit, pakai model yang tercatat di data tersebut. |
| Periode (Tanggal Mulai–Akhir) | `dateStart`,`dateEnd` | Rentang **data** yang dianalisis (bukan tanggal kerja), `YYYY-MM-DD`. Tampil "20 Nov 00:00 - 26 Nov 2026 23:59". |
| Type | `type` | `Private` (klien tertentu, rahasia), `Internal` (tim AutoAudit), `Public` (boleh disebar), atau teks bebas (mis. `Owner Only`). |
| Tokens | `tokens` | `null` = otomatis dari isi & model (default). Isi angka hanya bila ada angka token nyata dari proses AI. |
| Content (Markdown) | `markdownFile` / `markdown` | Isi laporan. Halaman dipecah otomatis menurut panjang konten. |
| Font / Ukuran | `font`,`fontSize` | Default `Inter`, `10.5`. Pilihan: Inter, Roboto, Poppins, Lora, Merriweather, Arial, Georgia, Times New Roman, Courier New. Tabel padat → 9.5. |
| Ukuran kertas | `paper` (+`paperW`,`paperH` cm bila `Custom`) | `A4` default. `Letter`, `Legal`, `Custom`. |
| Orientasi | `orientation`,`autoOrientation` | `portrait`; `autoOrientation:true` otomatis landscape bila ada tabel ≥12 kolom. |
| Margin (cm) | `margin` (angka) atau `{top,right,bottom,left}` | Default 1.5. |
| Per halaman | `pageOverrides` | Dari `saran_pageOverrides` hasil review. Contoh `{ "1": {"enabled":true,"paperSize":"A4","orientation":"landscape"} }` atau custom `{"enabled":true,"paperSize":"Custom","paperW":42,"paperH":21,"orientation":"landscape"}` (index halaman mulai 0). |

## Aturan menulis Markdown (renderer situs mendukung subset ini)
- `##` judul bagian utama (boleh 1 emoji di depan), `###` sub-bagian. Jangan pakai `#` (judul dokumen sudah di header).
- **tebal**, *miring*, `kode`, [tautan](https://…), daftar `-` / `1.`, kutipan `>`, garis pemisah `---`.
- Tabel GFM `| a | b |` + baris `|---|---:|` (`:` kanan = angka rata kanan). Maks ±7 kolom di A4 portrait;
  lebih dari itu pecah tabel atau biarkan auto-landscape (≥12 kolom). Isi sel singkat; kalimat panjang taruh di bawah tabel.
- Grafik: `<svg …>` inline (raw HTML diteruskan apa adanya) — bar sederhana, lebar ≤ 640px, label jelas.
- Badge/warna: `<span style="color:#dc2626">…</span>` secukupnya. Jangan CSS global / `<style>` yang mengubah layout.
- Struktur standar: Ringkasan Eksekutif (3–5 poin) → Angka utama (tabel kecil) → Detail per bagian → Temuan & Rekomendasi → Catatan data/metodologi.
- Angka format Indonesia (1.234; Rp 12.500.000; 12,5%). Sebut sumber & periode data. Data kosong → tulis "Tidak ada data", jangan 0 palsu.
- Jangan menulis data pribadi pelanggan yang tidak perlu (nomor HP lengkap → samarkan `0812****789`).

## Bahasa laporan — WAJIB skill `ux-writing-id`
Sebelum dikirim ke FlexiblePDF: ringkasan di atas (3–5 poin), judul bagian = kesimpulan, angka → makna → tindakan,
kalimat ≤ 25 kata, tanpa bahasa surat dinas. Jalankan `python3 tools/cek_bahasa.py konten.md` sampai `ok: true`.
