"""Penjaga gaya pesan chat (aturan bersama/aturan-komunikasi.md, DIKUNCI untuk semua bot).

periksa(teks) → (pelanggaran, saran). Pelanggaran = pesan DITOLAK sebelum terkirim; saran = peringatan saja.
"""
from __future__ import annotations

import re

MAKS_KATA = 120   # ± 35 detik baca di HP
MAKS_BOLD = 2
MAKS_POIN = 5

_HEADING = re.compile(r"^\s{0,3}#{1,6}\s+\S", re.M)
_BOLD = re.compile(r"\*\*[^*\n]+?\*\*")
_POIN = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+", re.M)
_URL = re.compile(r"https?://\S+|<[@#][!&]?\d+>|@\[user:[0-9a-fA-F-]{36}\]")
# "Kosong: 0", "Status: selesai", "Total: 5 item" — label pendek + nilai pendek di satu baris
_LABEL = re.compile(r"^\s*(?:[-*•]\s*)?\**([A-Za-zÀ-ÿ][\w ()/-]{0,24}?)\**\s*:\s*\**([^\n:]{1,24}?)\**\s*\.?\s*$", re.M)
_PROSES = re.compile(r"\b(saya|aku|\w+ )?(klik|mengeklik|membuka menu|buka menu|navigasi|scroll|login ke|refresh halaman)\b", re.I)
_KAKU = re.compile(r"\b(apabila|berkenan|dengan hormat|demikian|terlampir|bersama ini|sehubungan dengan)\b", re.I)
_KUTIP_UI = re.compile(r"(tombol|menu|tab)\s+[\"“'‘][^\"”'’]+[\"”'’]", re.I)


def periksa(teks: str) -> tuple[list[str], list[str]]:
    t = teks or ""
    lang, saran = [], []
    if _HEADING.search(t):
        lang.append("Ada heading/sub-judul (#). Chat tidak boleh berformat dokumen.")
    if "`" in t:
        lang.append("Ada backtick kode. Tulis biasa saja; kode/detail teknis lampirkan sebagai file.")
    nb = len(_BOLD.findall(t))
    if nb > MAKS_BOLD:
        lang.append(f"Bold dipakai {nb} kali. Maksimal {MAKS_BOLD}, hanya untuk status krusial.")
    label = [m.group(0).strip() for m in _LABEL.finditer(t) if not _URL.search(m.group(0))
             and not re.match(r"\s*Q-?\d+", m.group(0), re.I)]
    if label:
        lang.append(f"Pola Label: Nilai ({label[0][:40]}). Ubah jadi kalimat biasa, misal 'Sudah tidak ada yang kosong'.")
    kata = len(_URL.sub("", t).split())
    if kata > MAKS_KATA:
        lang.append(f"Terlalu panjang ({kata} kata, maks {MAKS_KATA} ≈ 35 detik baca). Pangkas, atau lampirkan detailnya.")
    np = len(_POIN.findall(t))
    if np > MAKS_POIN:
        lang.append(f"{np} poin. Maksimal {MAKS_POIN}; gabungkan yang mirip.")
    if _KUTIP_UI.search(t):
        lang.append("Nama tombol/menu ditulis dalam tanda kutip. Tulis biasa saja.")
    if _PROSES.search(t):
        saran.append("Sepertinya menceritakan langkah/klik. Laporkan hasilnya saja kecuali diminta atau ada error.")
    if _KAKU.search(t):
        saran.append("Ada kata kaku ala surat dinas. Pakai bahasa kerja sehari-hari.")
    panjang = [ln for ln in t.splitlines() if _POIN.match(ln) and len(ln) > 140]
    if panjang:
        saran.append("Ada poin yang lebih dari satu baris. Persingkat.")
    return lang, saran


def tolak(teks: str, bidang: str) -> dict | None:
    """None kalau lolos; dict DITOLAK_GAYA kalau melanggar (tidak ada yang terkirim)."""
    lang, saran = periksa(teks)
    if not lang:
        return None
    return {"status": "DITOLAK_GAYA", "bidang": bidang, "pelanggaran": lang, "saran": saran,
            "instruksi": "Pesan BELUM terkirim. Tulis ulang sesuai Aturan Komunikasi & Laporan di SOP-mu "
                         "(kesimpulan dulu, kalimat natural, tanpa heading/backtick/Label: Nilai, bold maks 2, "
                         "di bawah 35 detik baca), lalu panggil tool yang sama lagi."}
