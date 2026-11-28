---
name: ux-writing-id
description: Aturan UX writing Bahasa Indonesia (adaptasi UX Writing Skill, MIT) WAJIB setiap menulis/mengedit teks yang dibaca PM, klien, atau pengguna: isi laporan PDF/rekap/audit, judul & kartu dashboard/CRM, tombol, pesan error, empty state, toast, notifikasi, ringkasan Discord. Berisi pola teks, aturan laporan (kesimpulan dulu, angka→makna→tindakan), nada, dan pemeriksa otomatis tools/cek_bahasa.py.
---

# UX Writing (Bahasa Indonesia): bahasa laporan, dashboard, CRM, dan pesan

Arahan PM (28 Nov 2026): semua teks yang dibaca orang harus enak dibaca, jelas, dan berguna. Ini berlaku untuk
laporan PDF, dashboard, CRM Page, tombol, pesan error, notifikasi, dan ringkasan.

Dasar skill ini adalah **UX Writing Skill** (Christopher Greer, MIT, v1.6.0). Salinan lengkapnya ada di
`upstream/`, berbahasa Inggris dan bisa dipakai offline. Skill ini menyesuaikannya untuk Bahasa Indonesia dan
untuk konteks Kantor AI (laporan audit WhatsApp, dashboard AutoAudit).

- **Pesan chat** (balasan Discord, komentar Notion, laporan singkat ke PM) WAJIB ikut `bersama/aturan-komunikasi.md`
  (dikunci di SOP semua bot dan dijaga kode). Skill ini untuk dokumen: PDF, dashboard, CRM, tombol, error.
- **Dipakai bersama:** `laporan-pdf`, `dashboard-crm-html`, `markasui-lokal`, dan `kantor-prompt-engineer`.
- **Wajib setiap kali:** menulis atau mengedit teks yang akan dibaca PM, klien, atau pengguna.

## 4 standar (urutan edit)
1. **Berguna:** setiap kalimat membantu pembaca mengambil keputusan atau tindakan. Kalau tidak, buang.
2. **Ringkas:** kata paling sedikit tanpa kehilangan makna. Setiap kata harus punya tugas.
3. **Wajar:** terdengar seperti orang yang sopan berbicara, bukan mesin atau surat dinas. Bacakan keras-keras.
4. **Jelas:** satu makna, istilah konsisten, kata kerja spesifik, angka tepat.

## Aturan dasar Bahasa Indonesia
- **Huruf kapital gaya kalimat:** kapital hanya di awal kalimat/label dan nama diri.
  - Benar: "Simpan perubahan", "Ringkasan penjualan".
  - Salah: "Simpan Perubahan", "Ringkasan Penjualan".
  - Berlaku untuk judul kartu, tombol, label, dan header tabel.
- **Sapaan konsisten dalam satu produk:**
  - Laporan dan dashboard klien: "Anda", atau lebih baik tanpa sapaan ("Unduh laporan").
  - Discord kantor: santai, seperti biasa.
  - Jangan mencampur "Anda" dan "kamu" dalam satu dokumen.
- **Kalimat aktif untuk ajakan:**
  - Instruksi ke pembaca memakai bentuk aktif dan perintah ("Pilih periode", "Hubungi klien hari ini").
  - Status dari sistem boleh pasif karena itu wajar dalam Bahasa Indonesia ("Data disimpan", "Laporan
    dikirim"). Jangan memaksakan aturan 85% kalimat aktif dari versi Inggris.
- **Kata pengisi, buang:**
  - "dalam rangka", "adapun", "yang mana", "untuk melakukan", "telah dilakukan", "merupakan", "sebagai berikut",
    "perlu diketahui bahwa", "pada dasarnya", "dapat dilihat bahwa".
  - Contoh: "melakukan pengecekan" jadi "mengecek".
- **Pleonasme, hindari:** "sangat ... sekali", "para ... -ers", "agar supaya", "demi untuk", "mulai dari ... hingga ...".
- **Istilah asing umum di tim** (deal, follow-up, win rate, leads, CRM) boleh dipakai, asal konsisten.
  - Pilih satu istilah per konsep untuk satu dokumen: "quotation" atau "penawaran", jangan berganti-ganti.
  - Istilah yang mungkin asing bagi pembaca dijelaskan saat pertama muncul.
- **Format angka id-ID:**
  - Uang dan persen: Rp 12.500.000; 12,5%.
  - Tanggal: 28 Nov 2026. Rentang: 1–7 Nov.
  - Nominal besar di kartu KPI: "Rp 1,2 M" / "Rp 850 jt" (konsisten satu gaya). Satuan selalu ditulis.
- **Nama field teknis tidak pernah tampil:**
  - Contoh nama teknis: `snake_case`, `camelCase`, ID, nama tabel, `null`, `undefined`, `NaN`.
  - Terjemahkan jadi label manusia: `last_followup_at` jadi "Follow-up terakhir".
  - Nilai kosong tampil sebagai "–" atau "Belum ada".

## Pola teks antarmuka (dashboard / CRM / modal)
| Elemen | Pola | Contoh baik | Hindari |
|---|---|---|---|
| Judul halaman/kartu | frasa benda, ≤ 40 karakter | "Pipeline bulan ini" | "Dashboard Data Pipeline Penjualan Sales Bulanan" |
| Tombol | **kata kerja + objek**, 1–3 kata, ≤ 25 karakter | "Simpan catatan", "Unduh laporan", "Hapus kontak" | "OK", "Submit", "Proses", "Klik di sini", "Ya" |
| Tombol hapus/berbahaya | sebut objeknya | "Hapus 3 kontak" | "Hapus" saja di dialog |
| Dialog konfirmasi | judul = pertanyaan tindakan; isi = akibatnya | "Hapus kontak ini?" / "Riwayat chat-nya ikut terhapus dan tidak bisa dikembalikan." | "Apakah Anda yakin?" |
| Error validasi (inline) | [Field] + syarat | "Nomor WA harus diawali 62" | "Input tidak valid" |
| Error sistem | [Apa yang gagal]. [Kemungkinan sebab]. [Langkah pulih]. | "Data gagal disimpan. Koneksi ke AutoAudit terputus. Coba lagi sebentar lagi." | "Terjadi kesalahan", "Error 500", "Anda salah memasukkan…" |
| Berhasil (toast) | [Objek] + hasil, singkat, proporsional | "Catatan disimpan" | "Selamat!!! Data Anda telah berhasil disimpan ke dalam sistem" |
| Kosong (empty state) | apa yang terjadi + apa yang bisa dilakukan | "Data belum diterima. Halaman akan terisi otomatis setelah CRM Page mengirim data." | "No data", "Kosong" |
| Hasil filter kosong | sebut filternya + jalan keluar | "Tidak ada klien bernama \"Sinar\". Coba kata lain atau hapus filter." | "Data tidak ditemukan" |
| Label field | frasa benda | "Nama klien" | "Masukkan nama klien di sini" |
| Teks bantuan | kata kerja di depan + alasan | "Isi nomor WA agar pengingat bisa dikirim." | placeholder sebagai pengganti label |
| Notifikasi | kata kerja di depan + konteks, 10–15 kata | "Tindak lanjuti 4 leads yang belum dibalas lebih dari 24 jam." | "Pemberitahuan penting!" |
| Tooltip/ikon | ikon selalu punya teks/aria-label | `aria-label="Tutup"` | ikon tanpa label |

Aksesibilitas:
- Jangan andalkan warna saja. Badge merah tetap punya teks "Hilang" atau ikon.
- Tautan deskriptif: "Lihat detail PR-1386", bukan "di sini".

## Laporan (PDF, rekap, audit, ringkasan di Discord)
1. **Mulai dari kesimpulan.**
   - Bagian paling atas adalah **Ringkasan**: 3–5 poin, isinya temuan terpenting plus tindakannya.
   - Pembaca sibuk harus cukup membaca bagian ini saja.
2. **Judul bagian berisi kesimpulan,** bukan sekadar topik.
   - Lebih baik: "Win rate turun 8 poin karena follow-up terlambat".
   - Kurang baik: "Analisis win rate".
3. **Angka, lalu makna, lalu tindakan:**
   - Angka saja tidak cukup. Contoh: "Respons pertama rata-rata 47 menit (target 15). 6 dari 9 leads yang
     terlambat tidak jadi deal. Usulan: aktifkan pengingat otomatis."
   - Bandingkan angka dengan sesuatu: target, periode lalu, atau rata-rata tim.
4. **Panjang kalimat dan paragraf:**
   - Kalimat 8–14 kata ideal, **maksimal 25**.
   - Satu paragraf memuat satu gagasan dan 2–4 kalimat.
   - Daftar berpoin untuk hal yang setara.
5. **Rekomendasi bisa dieksekusi:**
   - Isinya: siapa, melakukan apa, kapan, dan ukuran berhasilnya.
   - Contoh: "Sales Dewi menghubungi ulang 4 leads Toko Berkah sebelum Jumat".
   - Hindari "perlu ditingkatkan".
6. **Nada:**
   - Objektif dan tidak menyalahkan individu dengan kasar. Fokus ke perilaku dan dampaknya.
   - Pujian tetap spesifik ("Andi membalas 92% chat < 5 menit"), bukan "kinerja baik".
7. **Kutipan chat:**
   - Hanya yang mendukung temuan. Singkat, dengan tanggal dan pengirim.
   - Nomor telepon disamarkan (6281****789).
8. **Tutup dengan langkah berikutnya,** bukan basa-basi ("Demikian laporan ini kami sampaikan…" dibuang).

## Nada sesuai keadaan pembaca
| Keadaan | Nada | Contoh |
|---|---|---|
| Frustrasi (gagal/error) | empatik, langsung ke solusi | "Laporan belum bisa diunduh. Coba lagi dalam 1 menit; data Anda aman." |
| Bingung (fitur baru) | sabar, menjelaskan | "Skor ini dihitung dari kecepatan balas dan kelengkapan follow-up." |
| Percaya diri (pengguna rutin) | efisien | "3 leads baru" |
| Hati-hati (hapus, kirim massal) | serius, transparan | "Pesan akan dikirim ke 120 kontak dan tidak bisa dibatalkan." |
| Berhasil | positif, proporsional | "Laporan terkirim ke Drive" |

## Proses kerja (wajib sebelum menyerahkan)
1. Tulis draf: "Kalau menjelaskan langsung ke PM, aku akan bilang apa?"
2. Edit 4 tahap: berguna, lalu ringkas, lalu wajar, lalu jelas.
3. Jalankan pemeriksa otomatis dan perbaiki semua temuan `wajib`:
   ```bash
   node tools/uji_dashboard.mjs hasil.html --payload contoh.json   # menulis <screenshot>.dom.html (teks hasil render)
   python3 tools/cek_bahasa.py <screenshot>.dom.html             # dashboard / CRM: cek teks yang BENAR-BENAR tampil
   python3 tools/cek_bahasa.py laporan.md        # isi laporan sebelum dikirim ke FlexiblePDF
   ```
   - Alat ini memeriksa: frasa terlarang, tombol Title Case atau generik, kalimat > 25 kata, nama field teknis
     yang tampil, campuran Anda/kamu, kata pengisi, dan placeholder (Lorem, TODO, undefined, NaN).
   - Temuan `saran` boleh dipertahankan kalau ada alasan.
4. Untuk pola yang lebih detail dan contoh sebelum/sesudah, baca `upstream/references/patterns-detailed.md`,
   `upstream/templates/error-message-template.md`, `upstream/templates/empty-state-template.md`, dan
   `upstream/examples/real-world-improvements.md`.
   - Prinsipnya diambil, contohnya diterjemahkan dengan aturan di atas.

## Jangan
- "Terjadi kesalahan" tanpa sebab dan jalan keluar. Kode error mentah. Menyalahkan pengguna.
- Title Case di tombol dan judul. Tanda seru berlebihan. Huruf kapital semua untuk penekanan.
- Bahasa robot atau surat dinas ("Dengan hormat", "Demikian disampaikan", "Mohon untuk dapat…").
- Nama field teknis, `null`/`undefined`, atau angka tanpa satuan dan pembanding di laporan.
- Mencampur istilah ("quotation" dan "penawaran") atau sapaan ("Anda" dan "kamu") dalam satu dokumen.
