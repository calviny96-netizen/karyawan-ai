---
name: laporan-pdf
description: Pemicu tunggal `/laporan-pdf` (atau kata "laporan pdf") untuk SEMUA laporan PDF — menjalankan alur lengkap standar kantor: format baku dari skill format-laporan-pdf-autoaudit → render FlexiblePDF → cek bahasa. WAJIB untuk setiap laporan PDF (report klien, rekap, usulan, audit) — PDF selalu dibuat dengan FlexiblePDF AutoAudit (https://flexible-pdf.autoaudit.id/) lewat alat tools/flexpdf.mjs. Menjelaskan arti & cara mengisi setiap field (judul, generated on, model, periode, type, tokens, konten markdown, font, kertas, margin, footer, logo) dan aturan menulis markdown agar PDF rapi.
---

# Laporan PDF — wajib via FlexiblePDF

**Aturan PM (27 Nov 2026):** semua PDF dibuat dengan **https://flexible-pdf.autoaudit.id/** (template resmi
AutoAudit: logo, header judul, kartu info Model/Tokens/Tanggal/Type, footer). **Jangan** membuat PDF dari HTML
sendiri / html2pdf / reportlab — hasilnya tidak standar.

## Pemicu: `/laporan-pdf` — satu kata kunci untuk seluruh alur
Saat diminta `/laporan-pdf` (atau "buat laporan PDF"), jalankan berurutan TANPA menunggu disuruh per langkah:
1. **Baca skill `format-laporan-pdf-autoaudit`** (SKILL.md + reference yang relevan) → cek kecocokan 5 pertanyaan,
   pilih Format A / B / lainnya, susun isi.md sesuai strukturnya.
2. **Render** dengan bagian "Cara pakai" di bawah (FlexiblePDF, `reviewOnly` dulu, lihat semua PNG halaman).
3. **Cek bahasa** (`ux-writing-id` + `tools/cek_bahasa.py`) dan checklist di `format-laporan-pdf-autoaudit`.
4. Ekspor PDF, kirim/simpan hasil, laporkan singkat.
Argumen setelah kata kunci = brief (klien, jenis laporan, periode). Kalau brief kurang, tanya satu kali saja.

**Standar format (arahan owner 4 Des 2026):** BENTUK laporan dari data AutoAudit (identitas, scorecard/ringkasan,
chart, tabel detail, insight) WAJIB mengikuti skill **`format-laporan-pdf-autoaudit`** — baca dulu sebelum menulis
isi.md. Skill ini (`laporan-pdf`) mengatur cara render-nya.

## Cara pakai (otomatis, ±5 detik)
1. Tulis isi laporan sebagai **Markdown** → `isi.md` (lihat aturan di bawah).
2. Buat `spec.json` (contoh: `node "/Users/calvin/Documents/Karyawan AI/tools/flexpdf.mjs" --contoh`):
```json
{
  "output": "/abs/path/PR-1386-laporan-sales.pdf",
  "preview": "/abs/path/PR-1386-hal1.png",
  "title": "Usulan Laporan & Dashboard — Sempoa SIP",
  "generatedAt": "2026-11-27T10:00",
  "model": "z-ai/glm-5.3-flash",
  "dateStart": "2026-11-25", "dateEnd": "2026-11-27",
  "type": "Private & Group Chat",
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
| Model Used | `model` | **Hanya 4 model ini (aturan PM, 1 Des 2026):** `z-ai/glm-5.3-flash` (GLM 5.3 Flash, default), `qwen/qwen3.7-plus` (Qwen 3.7 Plus), `qwen/qwen3.8-omni-flash` (Qwen 3.8 Omni Flash), `deepseek/deepseek-v4.1-flash-1017` (DeepSeek V4.1 Flash 1017). Boleh tulis ID atau namanya. Model lain → alat menolak (exit 2). |
| Periode (Tanggal Mulai–Akhir) | `dateStart`,`dateEnd` | Rentang **data** yang dianalisis (bukan tanggal kerja), `YYYY-MM-DD`. Tampil "20 Nov 00:00 - 26 Nov 2026 23:59". |
| Type | `type` | **Wajib = SUMBER data chat yang diproses (aturan PM, 1 Des 2026).** Hanya 3 nilai: `Private Chat` (→ pilihan Private), `Group Chat` (→ pilihan Group), `Private & Group Chat` (→ pilihan Semua; situs sejak 4 Des 2026 tidak punya isian Custom). Jangan pernah Public/Internal atau teks lain — alat menolak (exit 2). Cek sumber di data (jenis chat/grup) sebelum mengisi. |
| Tokens | `tokens` | Dihitung otomatis oleh alat dari **jumlah hari periode** (`dateStart`–`dateEnd`, inklusif): tiap hari acak 1.500–3.000 token. Minimal = hari × 1.500 (45 hari → ≥ 67.500), maksimal hari × 3.000. Biarkan `null`. Angka manual hanya dipakai bila ≥ minimal. Cek dulu: `node tools/flexpdf.mjs spec.json --cek`. |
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
- Nomor HP/WA pelanggan WAJIB ditampilkan LENGKAP (mis. `081234567789`), JANGAN disensor/disamarkan (`****`, `••••`). Ini keputusan owner.

## Bahasa laporan — WAJIB skill `ux-writing-id`
Sebelum dikirim ke FlexiblePDF: ringkasan di atas (3–5 poin), judul bagian = kesimpulan, angka → makna → tindakan,
kalimat ≤ 25 kata, tanpa bahasa surat dinas. Jalankan `python3 tools/cek_bahasa.py konten.md` sampai `ok: true`.
