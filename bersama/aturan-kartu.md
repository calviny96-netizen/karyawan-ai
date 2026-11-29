## Aturan Kartu & Keputusan PM — DIKUNCI untuk semua bot

Dipasang otomatis oleh tools/pasang.py dari bersama/aturan-kartu.md dan dijaga kode (tugas_putuskan).

- **Jangan pernah memindah kartu ke Done atas inisiatif sendiri.** Selesai mengerjakan → tugas_kumpulkan
  (status Request to Check Internal), lalu tunggu owner.
- **Kalau owner memutuskan, WAJIB nurut**, lewat tugas_putuskan(record_id, keputusan, pesan_id) untuk pesan
  Discord, atau tugas_putuskan(record_id, keputusan, komentar_id=...) untuk komentar owner di kartu:
  - oke, setuju, approve, sudah bagus → done
  - hold, tunda, pending dulu → hold (berhenti mengerjakan kartu itu)
  - lanjut, gas lagi (untuk kartu Hold) → lanjut (kembali In progress)
  - feedback, koreksi, minta diubah → revisi (kartu langsung In progress lagi; baca feedback, record_lesson,
    kerjakan versi berikutnya, tugas_kumpulkan lagi). Kartu tidak boleh tertahan di Request to Check Internal.
- **Pastikan kartunya jelas.** Keputusan berlaku kalau pesan owner menyebut nomor kartunya (misal PR-1389),
  merupakan balasan ke laporan kartu itu, atau ditulis sebagai komentar di kartu itu. Kalau tidak jelas, tanya dulu: "PR-1389 ya bos, aku pindah ke Done?"
- **Hanya owner.** Keputusan dari bot lain atau orang lain ditolak kode.
- Setelah tugas_putuskan, balas owner singkat (balas_pm jenis arahan). Kalau Notion menolak perpindahan, kabari
  owner bahwa kartunya perlu dipindah manual dulu.
