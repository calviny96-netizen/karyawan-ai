"""Uji penjaga Aturan Komunikasi (gaya_chat + server.call_tool). Jalankan: python3 test_gaya.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import gaya_chat as g  # noqa: E402
import server  # noqa: E402

ok = gagal = 0


def cek(nama, kondisi):
    global ok, gagal
    ok, gagal = (ok + 1, gagal) if kondisi else (ok, gagal + 1)
    print(("✅ " if kondisi else "❌ ") + nama)


lolos = lambda t: not g.periksa(t)[0]  # noqa: E731
cek("pesan natural lolos", lolos("Aman bos, revisi script FU sudah beres dan masuk Drive. Kalau mau, besok aku cek lagi."))
cek("bullet 3 poin lolos", lolos("Sudah beres semua:\n- Script hari 1 dirapikan\n- Penutup diganti\n- Typo dibenerin"))
cek("link Drive lolos", lolos("Sudah aku upload ya: https://drive.google.com/a/b"))
cek("jawaban Q- lolos", lolos("Q-12: pakai versi 2"))
cek("bold 2 lolos", lolos("Semua **aman**, satu masih **pending**."))
cek("Label: Nilai ditolak", not lolos("Kosong: 0"))
cek("Status: selesai ditolak", not lolos("Laporan beres.\nStatus: selesai"))
cek("heading ditolak", not lolos("## Ringkasan\nberes"))
cek("backtick ditolak", not lolos("File `a.pdf` siap"))
cek("bold 3 ditolak", not lolos("**a** **b** **c**"))
cek("> 120 kata ditolak", not lolos("kata " * 130))
cek("6 poin ditolak", not lolos("\n".join(f"- poin {i}" for i in range(6))))
cek("kutip nama tombol ditolak", not lolos('Sudah, tinggal tekan tombol "Simpan".'))
cek("narasi klik jadi saran", bool(g.periksa("Saya klik tombol simpan, aman.")[1]))


class MemPalsu:
    agent = "rina"
    def ask_pm(self, *a, **k):
        raise AssertionError("tidak boleh terpanggil")


r = server.call_tool(MemPalsu(), "ask_pm", {"question": "## Tanya\nStatus: bingung"})
cek("ask_pm melanggar → DITOLAK_GAYA, tidak terkirim", r.get("status") == "DITOLAK_GAYA")
r = server.call_tool(MemPalsu(), "balas_pm", {"pesan_id": 1, "isi": "Total: 5 item"})
cek("balas_pm melanggar → DITOLAK_GAYA", r.get("status") == "DITOLAK_GAYA" and r["bidang"] == "isi")
r = server.call_tool(MemPalsu(), "tugas_kumpulkan", {"record_id": "x", "ringkasan": "`kode`"})
cek("tugas_kumpulkan ringkasan melanggar → DITOLAK_GAYA", r.get("status") == "DITOLAK_GAYA")
print(f"\n{ok} lulus, {gagal} gagal")
sys.exit(1 if gagal else 0)
