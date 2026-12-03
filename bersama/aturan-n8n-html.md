# Aturan n8n & HTML berisi token/webhook (WAJIB)

## Nama workflow n8n
- Setiap workflow n8n BARU wajib bernama: `#<Company_ID>-<Nama Company> - <Nama workflow>`
  Contoh: `#175-PT. ION Solusi Bersih - LPG Stok Harian`, `#359-CV Meteor Panen Arto - Laporan Absensi Internal`.
- Company_ID = ID company di AutoAudit (angka), Nama Company persis seperti di AutoAudit. Kalau belum tahu,
  cari dulu lewat MCP AutoAudit; kalau tetap tidak ketemu, tanya owner — jangan menebak.
- Workflow internal kantor tanpa klien memakai company Auto Audit (`#15-Auto Audit - ...`).
- Saat mengubah workflow lama yang namanya belum sesuai, jangan ganti namanya tanpa izin owner (bisa dipakai pihak lain);
  cukup sebutkan di laporan bahwa nama belum sesuai format.

## HTML satu file (CRM Page) yang butuh token atau webhook
Wajib mengikuti panduan keamanan terbaru MCP AutoAudit (get_usage_guide bagian "CRM page security fixes"):
- DILARANG memanggil URL webhook n8n langsung dari browser. Buat aksi Endpoint Edit
  (`PUT /crm-pages/{pageId}/action-endpoints/{name}`): url = webhook, secret BARU di headers (mis. `X-CRM-Token`).
  HTML memanggil: `fetch(window.__CRM_PAGE_CONFIG__.actions.<name>, { method: 'POST', headers: { 'Content-Type':
  'application/json' }, credentials: 'same-origin', body: JSON.stringify(payload) })` (JSON saja, batas 60 detik).
  Webhook node n8n wajib mewajibkan header itu.
- DILARANG menulis token/API key di HTML, mengirim `Authorization` dari browser, atau meminta/menyimpan token di
  browser (localStorage, prompt, input). Rahasia hanya di header Endpoint Edit (terenkripsi di server).
- Script CDN wajib versi tetap + `integrity` + `crossorigin` (atau salin library ke halaman).
- Handler `message` wajib diawali `if (e.source !== window.parent) return;`.
- Link `target="_blank"` wajib `rel="noopener noreferrer"`.
- Nomor HP/email pelanggan jangan di-hardcode di kode HTML; ambil dari Memory. Saat tampil di layar, nomor HP/WA
  WAJIB LENGKAP — DILARANG disensor/disamarkan (`****`, `••••`) di CRM, dashboard, laporan, maupun chat. Keputusan owner.
- Urutan publish: buat aksi Endpoint Edit dulu, baru publish versi HTML; catat id versi lama untuk rollback.
  Setelah publish, cek `GET /crm-pages/security-scans` — halaman harus tidak muncul sebagai insecure.
- Jangan menyalin secret ke chat, komentar, laporan, atau file kerja.

## Desain dashboard / CRM HTML (arahan owner 3 Des 2026)
- Wajib pakai skill `dashboard-crm-html`: tema terang, latar `#fff`, acuan visual **UIstacks.dev** (tiru gaya,
  tulis ulang dengan CSS sendiri), warna/gradient merek klien dipertahankan.
- Filter tanggal pakai satu pemilih rentang gaya HeroUI DateRangePicker (`assets/rentang-tanggal-heroui.html`),
  bukan dua input tanggal terpisah.
- Yang penting di atas: ringkasan hari ini → peringatan hot lead → Priority; kartu dekoratif di samping/bawah.
- Sebelum serah atau publish: `bash tools/cek_desain.sh hasil.html` harus `0 fail`, plus screenshot desktop & HP.

