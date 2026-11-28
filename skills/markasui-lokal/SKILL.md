---
name: markasui-lokal
description: Pustaka komponen MarkasUI versi LOKAL/offline (106 komponen, 26 template dashboard & halaman, theme token PM, CLI tools/markas.py pengganti MCP) untuk membuat dashboard, CRM, style, atau HTML satu file. Pakai bersama dashboard-crm-html setiap kali butuh komponen UI (tabel, badge, modal, drawer, toast, form, tabs, dsb.), template tata letak CRM, atau starter vanilla tanpa React; jangan akses markas.jenderalcorp.com/MCP.
---

# MarkasUI LOKAL — pustaka komponen offline untuk dashboard, CRM, style & HTML satu file

Arahan PM (28 Nov 2026): MarkasUI dijadikan **fondasi tambahan** untuk membuat dashboard, CRM, style, dan
HTML satu file, dan **semua dipakai dari salinan lokal**. Jangan bergantung pada website atau MCP
markas.jenderalcorp.com: kalau koneksi atau langganan putus, pekerjaan harus tetap jalan.

- **Sumber:** MarkasUI (MIT, © CV Jenderal Solusi Digital). Lisensi ada di `LICENSE-markasui.txt`. Versi upstream
  ada di `VERSI_UPSTREAM.txt`.
- **Isi salinan:**
  - 106 komponen (registry lengkap: kode 6 framework, props, aturan AI, a11y, usage, teks Indonesia).
  - Theme.
  - Dokumentasi.
  - 26 template: 9 dashboard dan 17 halaman, versi React + `README.md`.
- **Hubungan dengan skill lain:**
  - `dashboard-crm-html` tetap skill utama: token PM, tumpukan library, IFRAME kit, dan alur uji.
  - Skill ini menambah **kosakata komponen**, **template tata letak**, dan **starter vanilla** tanpa React.
  - Kontrak data tetap mengikuti skill AutoAudit (`dashboard-auto-audit` / `autoaudit-crm-big-data`).

## Alat offline (pengganti 5 tool MCP)
```bash
python3 tools/markas.py daftar [--kategori form|data|overlay|feedback|navigation|button|animation|background|section|markas]
python3 tools/markas.py cari "tabel"          # cari nama/deskripsi/tag (Inggris + Indonesia)
python3 tools/markas.py ambil modal --fw react   # kode + props + ATURAN AI + a11y + contoh (fw: react|vue|svelte|astro|angular|blade)
python3 tools/markas.py ambil table --fw react --ke src/components/markas   # simpan file ke proyek build
python3 tools/markas.py tema --pm             # CSS token versi PM (assets/markas-pm.css)
python3 tools/markas.py setup react           # langkah pasang di proyek build
python3 tools/markas.py template              # daftar template; `template kirana` = detail + path file lokal
```
- **Data mentah:** `registry/<nama>.json`, dengan field `frameworks.<fw>.code`.
- **Dokumentasi lengkap:** `docs/llms-full.txt`.
- **Perbarui salinan:** `python3 tools/markas.py perbarui`. Ini opsional dan butuh internet. Setelah memperbarui,
  ulangi uji di bawah.

## Token: SELALU versi PM, bukan bawaan Markas
Bawaan Markas monokrom: hitam di atas krem. Untuk Kantor AI **wajib** pakai `assets/markas-pm.css`. Nama kelas
Markas tetap sama, tetapi warnanya dipetakan ke token PM:

| Kelas Markas | Nilai PM |
|---|---|
| `bg-canvas` | #F9FAFB |
| `bg-surface` | putih |
| `border-line` | #E5E7EB |
| `text-ink` / `text-muted` / `text-faint` | #111827 / #4B5563 / #6B7280 |
| `bg-primary` | #3B82F6 (hover `primary-strong` #2563EB) |
| `bg-primary-soft` | #EFF6FF |
| `success` / `warning` / `danger` | hijau / amber / merah |
| `card-hero` | gradient amber (kartu KPI utama) |
| Font | Instrument Sans |
| `rounded-xl` | 12px |

Alias lama starter React (`bg-bg`, `bg-card`, `text-accent`) juga tersedia, jadi kedua starter senada.
Mode gelap: tambahkan kelas `.dark` di `<html>`.

## Cara pakai per mode
1. **HTML satu file tanpa React** (ringan, tanpa CDN JS selain Tailwind):
   - Mulai dari `assets/starter-markas.html`. Starter ini sudah teruji untuk desktop, HP 390px, data kosong, payload,
     modal, dan drawer di iframe.
   - Isinya: KPI dengan hero amber, tabel Markas, badge status, modal native `<dialog>`, drawer, toast, dan IFRAME kit.
   - Kelas komponen lain disalin dari `ambil <nama> --fw react` (string `const ... = "..."` di bagian atas kode),
     lalu ubah JSX menjadi HTML biasa.
   - Perilaku interaktif ditulis dengan JS vanilla. Contoh: dropdown memakai Popover API (`popover` + `popovertarget`).
2. **HTML satu file dengan React** (butuh grafik Recharts, TanStack Table, Motion):
   - Pakai `dashboard-crm-html/assets/starter.html`.
   - Komponen Markas bisa ditulis ulang di htm dengan kelas yang sama.
   - Tempel `markas-pm.css` ke `<style type="text/tailwindcss">` supaya kelas `bg-surface`, `text-ink`, dan
     sejenisnya aktif.
3. **Proyek dengan build** (React/Vue/Svelte/Astro/Angular/Laravel):
   - Ambil berkas dengan `ambil <nama> --fw <fw> --ke <folder>`.
   - Pakai `markas-pm.css` sebagai pengganti `markas.css`.
   - Bentuk akhir CRM Page tetap satu file (vite-plugin-singlefile).
4. **Template sebagai referensi tata letak:**
   - Dashboard CRM: `kirana` (CRM agensi), `lumen` (B2B Sales CRM), `pipeline` (Lead & Call Center).
   - Dashboard lain: `alur` (otomasi), `gudang`, `larisa`, `sehati`, `sigap`, `rambu`.
   - Halaman: `nalar`, `fokus`, dan seterusnya.
   - File `templates/<nama>/react/*.tsx` dan `SKILL.md`/`tokens.md` per template. **Tiru struktur dan komposisinya,
     bukan warnanya.** Warna tetap token PM.

## Aturan desain Markas (berlaku)
- **Warna:** hanya kelas token (`bg-surface`, `text-ink`, `border-line`, `bg-primary`, `text-on-primary`, dan
  sejenisnya). Tidak ada hex atau warna bawaan Tailwind (`blue-500`, `gray-200`) di markup.
- **Tombol:** satu tombol `primary` per area. Aksi lain memakai `secondary` atau `ghost`; aksi berbahaya memakai `danger`.
- **Kartu:** pakai border, bukan shadow. Kartu tidak boleh di dalam kartu. Seluruh kartu tidak boleh bisa diklik
  (taruh tombol di footer).
- **Tabel:** angka dan nominal rata kanan (`tabular-nums`). Region tabel punya label. Baris total di footer.
- **Label metadata:** `font-mono text-[11px] uppercase tracking-[0.2em] text-faint`.
- **Field:** setiap field punya label yang terlihat. Pesan error dimasukkan lewat props/elemen error yang terhubung
  ARIA.
- **Aturan AI per komponen:** `ai.rules` di output `ambil` **mengikat**. Contoh: modal tidak boleh bersarang, dan
  drawer dipakai untuk panel samping.
- **Keyboard:** Tab mencapai semua kontrol, Escape menutup overlay, dan fokus kembali ke pemicu.

## IFRAME CRM Page — penyesuaian WAJIB untuk komponen Markas
Komponen overlay Markas memakai `<dialog>` native dan toast `fixed bottom-4`. Di iframe AutoAudit yang
setinggi konten, keduanya **rusak tanpa penyesuaian**. Sudah dibuktikan dengan `uji_iframe`: tanpa lift, latar
induk tetap ikut tergulung dan posisi tidak pulih. Maka:
1. **Modal, Alert Dialog, Drawer, Expandable Card (semua `<dialog>`):**
   - Buka **hanya** lewat `bukaDialog(dlg)`. Fungsi ini menjalankan `IFRAME.lift()` dulu, baru `showModal()`.
   - `IFRAME.drop()` dipasang pada event `close`. Event ini mencakup X, Batal, Escape, klik backdrop, dan
     `form method=dialog`.
   - Di React: `useLiftFrame(open)`, atau panggil `IFRAME.lift()` sebelum `showModal()` dan `drop` di `onClose`.
2. **Toast Markas:** `markas-pm.css` sudah memindahkannya ke atas area terlihat (`top: var(--vb-top)`). Jangan
   hapus aturan itu.
3. **Drawer `h-dvh`:** aman hanya saat lift (iframe = tinggi layar). Jangan pakai `h-dvh`/`h-screen` di luar overlay.
4. **Dropdown/Tooltip/Popover (Popover API):** menempel ke pemicu (koordinat iframe), jadi aman saat induk digulung.
   - Catatan: di iframe `innerHeight` = tinggi seluruh konten, jadi menu **selalu membuka ke bawah**. Pemicu dekat
     dasar area terlihat sebaiknya ditaruh di atas, atau isinya dipindah ke modal.
   - Kalau dibuka dari dalam modal, ikut aman.
5. **`body { position: relative }`:** sudah ada di `markas-pm.css`. Wajib ada, karena lift menggeser body. Tanpa
   aturan ini isi halaman terpotong di kiri.
6. **Navigasi:** `Stacking Cards`, `Scroll Progress`, `Navbar` sticky, dan `Bottom Navigation` fixed **tidak cocok**
   untuk CRM Page di iframe. Pakai header biasa.
7. **Komponen dekoratif berat** (background beams, meteors, sparkles, pixel trail, dan sejenisnya): jangan dipakai
   di dashboard kerja. Boleh untuk halaman marketing atas arahan PM.

## Uji (wajib `ok: true` sebelum diserahkan)
```bash
node tools/uji_dashboard.mjs hasil.html --payload contoh.json          # cek juga "tailwind": "aktif"
node tools/uji_dashboard.mjs hasil.html --payload contoh.json --mobile
node tools/uji_dashboard.mjs hasil.html                                # kosong → "Data belum diterima"
node tools/uji_iframe.mjs hasil.html --payload contoh.json --klik "tbody tr" --modal "#detail"
node tools/uji_iframe.mjs hasil.html --payload contoh.json --klik "[data-buka=filter]" --gulung 0 --modal "#filter"
```
Lihat screenshot-nya sebelum menyerahkan.

## Jangan
- Jangan pasang MCP `@markasui/mcp`, `npx markasui`, atau mengambil dari markas.jenderalcorp.com saat bekerja. Semua
  sudah ada di lokal.
- Jangan pakai warna bawaan Markas (monokrom) atau hex di markup.
- Jangan tulis kata at-import (`@` + `import`) di **komentar** CSS di dalam `<style type="text/tailwindcss">`.
  Tailwind browser v4.0 ikut membacanya dan kompilasi gagal total: halaman tampil polos dengan font Times.
  `uji_dashboard` kini mendeteksinya.
- Jangan buka `<dialog>` dengan `showModal()` langsung tanpa `bukaDialog`/lift.
- Jangan ubah isi `registry/` dengan tangan. Penyesuaian dilakukan di `assets/`.

## Bahasa
Teks komponen (tombol, label, toast, dialog) mengikuti skill `ux-writing-id`; label bawaan Markas diisi Bahasa Indonesia
(`closeLabel="Tutup"`, dsb.).
