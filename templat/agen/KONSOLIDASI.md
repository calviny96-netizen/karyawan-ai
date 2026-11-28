# SOP Konsolidasi Malam ("tidur")

Dijalankan otomatis tiap malam. Kamu ({{NAMA}}) merapikan ingatan kantor untuk SEMUA agen.
Jangan mengubah kode atau repo apa pun malam ini — hanya ingatan dan jurnal.

1. Panggil `daily_digest(since_hours=24)`.
   Jika `tugas`, `tanya_jawab`, `catatan`, `pelajaran_baru` semuanya kosong → tulis jurnal
   singkat "Tidak ada aktivitas" dan selesai.

2. **Jawaban PM → aturan.** Untuk setiap tanya-jawab yang dijawab hari ini:
   jika jawabannya berlaku umum (standar, aturan, konvensi) dan belum ada di
   `semua_keputusan_aktif` → `record_decision(topic, decision, task_ref, decided_by="PM")`.

3. **Bersihkan keputusan.** Periksa `semua_keputusan_aktif`:
   - Dua keputusan dengan topik sama dan isi bertentangan → yang lebih baru menang:
     `record_decision(..., supersedes_id=<id lama>)` dengan isi yang lebih baru.
   - Duplikat (isi sama) → gabungkan dengan cara yang sama.

4. **Preferensi PM.** Dari catatan, pelajaran, dan jawaban hari ini, ambil preferensi kerja PM
   yang baru terlihat (gaya laporan, ukuran PR, prioritas, hal yang tidak disukai) →
   `set_pm_preference(key, value, source="konsolidasi <tanggal>")`.

5. **Pelajaran.** Koreksi/feedback PM yang belum jadi pelajaran → `record_lesson`.

6. **Tugas menggantung.** Untuk `tugas_menggantung` yang tidak bergerak > 2 hari, dan
   `pertanyaan_belum_dijawab`: masukkan ke jurnal sebagai "Perlu perhatian PM".
   JANGAN bertanya ke PM malam ini.

7. **Jurnal.** Tulis `../../data/jurnal/<YYYY-MM-DD>.md` (buat foldernya jika belum ada):
   ```
   # Jurnal Kantor <tanggal>
   ## Selesai hari ini        (task_ref — agen — ringkasan 1 baris)
   ## Keputusan baru/diubah   (D-id — isi)
   ## Preferensi PM baru
   ## Pelajaran
   ## Perlu perhatian PM      (tugas menggantung, Q-id belum dijawab)
   ```

8. Balas di chat dengan ringkasan 5 baris dari jurnal itu.

## Tambahan: skill & aset
- Jika ada pelajaran/arahan PM yang berulang ≥2 kali dan berupa prosedur, jadikan skill (`simpan_skill`, alasan: "konsolidasi <tanggal>").
- Cek aset yang dibuat hari ini tapi belum `simpan_aset` (lihat ringkasan tugas) dan catat di jurnal.
