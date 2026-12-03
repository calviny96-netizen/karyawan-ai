---
name: dashboard-crm-html
description: Pondasi UI bawaan (tema terang latar #fff, acuan visual UIstacks.dev, cek RYUX wajib) untuk membuat CRM, dashboard, atau dashboard HTML satu file (CRM Page AutoAudit di iframe): Tailwind v4, shadcn/Radix, Lucide, Tremor-style KPI, Recharts, TanStack Table, Motion, Sonner, Instrument Sans + token warna; starter teruji + aturan iframe (liftFrame untuk modal/drawer, scroll, toast) + alat uji. Pakai setiap kali diminta dashboard, CRM, papan, tabel interaktif, atau halaman HTML data.
---

# Dashboard / CRM / HTML satu file — pondasi UI bawaan

Arahan PM (27 Nov 2026): setiap membuat **CRM, dashboard, atau dashboard HTML satu file**, pondasinya adalah
tumpukan library dan token di bawah ini. Hasil akan dipasang di **iframe CRM Page AutoAudit**, jadi aturan
iframe (scroll, modal, popup) WAJIB diikuti dan diuji.

## Arahan PM terbaru (3 Des 2026) — MENGALAHKAN bagian lain yang bertentangan
1. **Tema terang, latar halaman `#fff`** (bukan `#F9FAFB`). Kartu putih dibedakan dengan garis tipis +
   bayangan berlapis halus (`box-shadow: 0 0 0 1px rgb(15 23 42/.07), 0 1px 2px …, 0 4px 12px -4px …`), bukan latar abu.
2. **Acuan visual: https://uistacks.dev** (lihat komponen Stat card, Run card, Data display, Charts). Itu library
   React berbayar sebagian — **tiru gayanya, jangan salin kodenya**: tulis ulang dengan Tailwind/CSS di halaman.
   Ciri: abu netral (`#0F172A` teks, `#64748B` redup, `#EEF0F3` garis), tombol utama gelap `#0F172A`,
   chip/segmented putih bergaris, radius 12–16px, animasi masuk halus + `prefers-reduced-motion`.
3. **Warna merek klien dipertahankan** (logo, garis merek, gradient kartu utama/hero milik klien). Lapisan UIstacks
   hanya merapikan sekitarnya.
4. **Yang penting di atas.** Urutan halaman utama: ringkasan "hari ini" yang ringkas → peringatan (hot lead
   terabaikan, terlambat) → daftar Priority. Kartu dekoratif (ulang tahun, janji, statistik bulan) di kolom
   samping / setelah Priority di HP. Baris hot diberi penanda kuat (garis merah 5px + latar merah tipis).
5. **Filter/periode ringkas:** satu baris di desktop, terlipat ("Atur") di HP; kalimat penjelasan panjang
   jangan memakan tempat.
6. **Filter tanggal = SATU pemilih rentang gaya HeroUI DateRangePicker** (bukan dua input tanggal
   terpisah): satu kolom "Rentang tanggal", kalender 2 bulan (1 bulan di HP), awal/akhir bulat biru, rentang
   pita biru muda, tombol cepat Hari ini · Bulan ini · Minggu lalu (Sen–Min) · Bulan lalu, Escape & panah keyboard. HeroUI asli butuh React +
   build → di HTML satu file pakai `assets/rentang-tanggal-heroui.html` (vanilla, menempel ke input lama).
   Popover-nya menempel ke kolom (aman di iframe); wadah induk jangan `overflow:hidden`.
7. **Teks minimal 12px**, nomor HP/WA tampil lengkap (tidak disensor).
8. **Cek RYUX wajib sebelum serah/publish:** `bash tools/cek_desain.sh hasil.html` → harus `0 fail`;
   perbaiki semua warn yang bisa, sisanya sebut di laporan. (RYUX = skill desain
   github.com/ryuxdsgn/design-intelligence: tanya konteks dulu, jangan mengarang harga/kebijakan, rancang
   kondisi kosong/error/loading.)

### Merapikan CRM klien yang SUDAH ADA (replika 1:1)
Jangan tulis ulang logika. Ambil HTML terbit (`GET /crm-pages/{id}/html`), **sisipkan lapisan CSS sebelum
`</style>`**: `assets/lapisan-uistacks.css` (token + komponen umum), lalu penyesuaian tata letak seperti contoh
`assets/contoh-vhl-prioritas.css` (CRM Vision Happy Life). Markup & JS tidak diubah. Uji dengan screenshot
desktop 1280 + HP 390 (`chromium --headless=new --screenshot`) dan `cek_desain.sh`, tunjukkan sebelum/sesudah
ke owner, baru publish (catat id versi lama untuk rollback).

## Hubungan dengan skill AutoAudit lain
- **Kontrak data tetap dari skill AutoAudit:** `dashboard-auto-audit` (payload `window.__CRM_PAGE_DATA__`, event
  `crm-page-data`, tanpa fetch API/token/ID memory, tanpa data palsu, nama field teknis tidak tampil),
  `autoaudit-crm-big-data` (Big Data Memory + Endpoint Edit), `edit-dashboard-auto-audit` (tulis balik).
- **Skill ini MENGGANTIKAN aturan visual lama** di skill tersebut (Plus Jakarta Sans, radius 14px, starter vanilla):
  pakai token & library di bawah.
- **Aturan iframe:** pola `liftFrame` di starter ini (dipelajari dari CRM Page asli "Funnel Ads Meta",
  crm-view/230) menggantikan pola `visibleBox` + kunci gulung manual di `edit-dashboard-auto-audit/references/iframe.md`.

## Fondasi tambahan: MarkasUI LOKAL (skill `markasui-lokal`)
Arahan PM (28 Nov 2026): kosakata komponen & template tata letak diambil dari **MarkasUI salinan lokal** —
offline, tanpa MCP/website. `python3 tools/markas.py cari|ambil|template|tema --pm`.
- Token tetap PM: tempel `skills/markasui-lokal/assets/markas-pm.css` ke `<style type="text/tailwindcss">` →
  kelas Markas (`bg-surface`, `text-ink`, `border-line`, `bg-primary`, …) dan alias starter ini sama-sama aktif.
- Butuh dashboard ringan tanpa React/grafik → `skills/markasui-lokal/assets/starter-markas.html` (vanilla,
  modal/drawer `<dialog>` + IFRAME kit, teruji). Butuh grafik/tabel canggih → starter React di skill ini.
- Overlay Markas (`<dialog>`) WAJIB dibuka lewat lift (`bukaDialog` / `useLiftFrame`), toast Markas memakai `--vb-top`.
- Komentar CSS di `<style type="text/tailwindcss">` TIDAK boleh berisi kata at-import — Tailwind browser v4.0 gagal
  kompilasi total (halaman polos). `uji_dashboard` melaporkan `"tailwind": "GAGAL kompilasi"`.

## Token inti (wajib senada)
| Token | Nilai |
|---|---|
| Font | **Instrument Sans** (Fontsource variable) |
| Ikon | **Lucide**, 20px, stroke 1.75, satu set saja |
| Latar halaman | **`#fff`** (arahan 3 Des 2026) |
| Kartu | putih, border `#E5E7EB`, radius **12px**, shadow sangat lembut |
| Aksen | `#3B82F6` (biru); soft `#EFF6FF` |
| Kartu utama (hero KPI) | gradient merek klien bila ada; kalau tidak, gradient amber `#F59E0B → #FBBF24`, teks putih |
| Grafik | biru `#3B82F6` + amber `#F59E0B`, grid `#E5E7EB`, sumbu `#6B7280` |
| Animasi | `calm-pulse` (notifikasi tenang), `bellShake` (lonceng), count-up angka, kartu masuk bertahap |

## Tumpukan library
| Kebutuhan | Library | Catatan |
|---|---|---|
| Utility CSS | **Tailwind CSS v4** | token lewat `@theme`; kelas komponen lewat `@utility` (BUKAN `@layer components` — di v4 kelas itu tidak bisa di-`@apply`) |
| Kartu, tabel, dialog, select | **shadcn/ui** (gaya) | pengganti **SweetAlert2** (→ Dialog/AlertDialog) dan **Select2** (→ Select/Combobox + cmdk) |
| Primitif aksesibel | **Radix UI** | Dialog, Popover, DropdownMenu, Tabs, Select, Tooltip |
| Ikon | **Lucide** (`lucide-react` / `lucide-static`) | |
| KPI, progress, grafik ala dashboard | **Tremor** (gaya) | kartu KPI + progress bar |
| Grafik | **Recharts** | garis & batang warna kustom biru/amber |
| Tabel data | **TanStack Table** | sort, filter, paginasi; headless → gaya Tailwind |
| Animasi | **Motion** (Framer Motion) | count-up (`animate`), masuk bertahap, transisi kartu |
| Toast | **Sonner** | pengganti **Toastr** |
| Font | **@fontsource-variable/instrument-sans** | |
| Tanggal & periode | **date-fns** (+ locale `id`) + **react-day-picker** | pemilih periode "Bulan ini" |
| Opsional | **Vaul** (drawer), **cmdk** (command palette Ctrl + .), **Magic UI** (gradient/kilau) | |

## Dua mode kerja
### A. HTML satu file (default untuk CRM Page AutoAudit) — tanpa build
Mulai dari **`assets/starter.html`** (sudah teruji: render, HP, payload, kosong, iframe). Isinya:
- Tailwind v4 lewat `@tailwindcss/browser@4.0.0`, font via jsDelivr Fontsource.
- **Import map** dengan versi DI-PIN dan **satu React**: semua library diambil dari esm.sh dengan
  `?external=react,react-dom` — tanpa ini React terduplikasi dan muncul error hooks.
- JSX tanpa build memakai **htm** (`` html`<${Komponen} prop=${x} />` ``).
- shadcn/ui & Tremor tidak dipasang sebagai paket (butuh build); komponennya **ditulis inline dengan gaya yang
  sama** di atas Radix + Tailwind (contoh: `Kpi`, `Panel`, `Badge`, `DetailDialog`, `TabelQuotation` di starter).
- Versi yang sudah teruji: react 18.3.1, recharts 2.12.7, @tanstack/react-table 8.20.5, motion 11.11.17,
  sonner 1.5.0, lucide-react 0.453.0, @radix-ui/react-dialog 1.1.2, date-fns 3.6.0, htm 3.1.1.
  Butuh library lain (mis. `@radix-ui/react-popover@1.1.2`, `vaul`, `cmdk`, `react-day-picker@8.10.1`)?
  Tambahkan ke import map dengan versi pasti + `?external=react,react-dom`, lalu **uji ulang**. Jangan naik
  ke versi mayor baru tanpa uji (API-nya berubah).

### B. Proyek dengan build (Vite + React + TS)
`npm i` paket di tabel, `npx shadcn@latest init` lalu `add card table dialog select ...`, Tremor via
komponen copy-paste (Tremor Raw), font `@fontsource-variable/instrument-sans`. Token sama di `@theme`.
Kalau target akhirnya CRM Page, hasil build harus dijadikan **satu file** (mis. `vite-plugin-singlefile`).

## Aturan IFRAME — wajib (CRM Page = `<iframe scrolling="no">` setinggi kontennya, induk yang menggulung)
1. **Setiap modal / dialog / AlertDialog / drawer (Vaul) / sheet / lightbox** memanggil `useLiftFrame(open)`
   (vanilla: `IFRAME.lift()` saat buka, `IFRAME.drop()` di **fungsi penutup tunggal**). Selama terbuka iframe
   jadi penuh layar → modal `position:fixed` benar-benar di tengah layar, latar induk otomatis terkunci;
   saat ditutup lewat jalur apa pun (X, Batal, Escape, klik luar, sukses simpan) semuanya pulih termasuk posisi gulung.
2. **Jangan `position: sticky`** untuk header/toolbar (tidak menempel di iframe setinggi konten).
3. **Toast** (Sonner) mengikuti area terlihat lewat CSS var `--vb-top` (sudah di starter). Notifikasi lain
   yang mengambang: pakai `top: var(--vb-top)` juga.
4. Popover / dropdown / tooltip yang menempel ke elemen (Radix, Recharts) **aman** tanpa lift karena
   koordinatnya relatif ke elemen pemicu. Popover yang dibuka **dari dalam modal** juga aman karena modal sudah lift.
5. `position: fixed` hanya boleh di dalam portal yang sedang lift (dialog/drawer). Di tempat lain → jangan.
6. z-index: konten < drawer < dialog < toast. Satu fungsi penutup per modal.
7. Semua akses ke halaman induk di dalam `try/catch` (sudah di `IFRAME`): dibuka langsung / beda origin → perilaku biasa.
8. Tinggi iframe diatur induk dari tinggi konten: hindari elemen `100vh`/`h-screen` di halaman (bikin tinggi melar).

## Alur kerja
1. Baca kontrak data (skill `dashboard-auto-audit` / `autoaudit-crm-big-data`) & contoh payload/memory dulu.
2. Salin `assets/starter.html` → ubah **BAGIAN 1** (`barisDariPayload`), **BAGIAN 2** (komponen), **BAGIAN 3** (halaman).
   Jangan hapus IFRAME KIT.
3. Uji render (wajib, semua harus `ok: true`):
   ```bash
   node tools/uji_dashboard.mjs hasil.html --payload contoh.json          # desktop + screenshot
   node tools/uji_dashboard.mjs hasil.html --payload contoh.json --mobile # HP 390px, tanpa scroll horizontal
   node tools/uji_dashboard.mjs hasil.html                                # payload kosong → kotak "Data belum diterima"
   node tools/uji_iframe.mjs hasil.html --payload contoh.json --klik "<pemicu modal>" --modal "[role=dialog]"
   ```
   `uji_iframe` meniru induk AutoAudit (navbar + `<main>` penggulung + iframe auto-resize) dan memeriksa:
   modal terlihat di layar setelah induk digulung, latar terkunci, Escape memulihkan semuanya. Ulangi untuk
   setiap jenis modal/drawer. Lihat screenshot-nya (Read) sebelum menyerahkan.
4. Serahkan satu file `.html` + catatan bagian payload yang diharapkan; simpan dengan `simpan_aset`
   (jenis `dashboard`, klien, kata kunci) agar tugas berikutnya melanjutkan versi terakhir.

## Jangan
- Versi library tanpa pin (`@latest`, `@4`), atau React lebih dari satu salinan.
- `fetch` ke API AutoAudit, token, ID memory di dalam HTML; data contoh tampil tanpa `#demo`.
- Modal tanpa `useLiftFrame`, header sticky, `position:fixed` di luar modal yang lift.
- Campur set ikon lain, font lain, warna di luar token tanpa arahan PM.
- SweetAlert2, Select2, Toastr, Chart.js/ApexCharts untuk dashboard baru (sudah ada penggantinya di atas).

## Bahasa di dashboard — WAJIB skill `ux-writing-id`
Tombol = kata kerja + objek (gaya kalimat), error = [apa gagal]. [sebab]. [langkah], empty state menjelaskan + memberi jalan,
tanpa nama field teknis. Setelah `uji_dashboard`, jalankan `python3 tools/cek_bahasa.py <screenshot>.dom.html` sampai `ok: true`.
