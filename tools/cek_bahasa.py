#!/usr/bin/env python3
"""Pemeriksa UX writing Bahasa Indonesia (skill ux-writing-id) — offline.

  python3 tools/cek_bahasa.py hasil.html   # teks yang TAMPIL di dashboard/CRM (script/style dibuang)
  python3 tools/cek_bahasa.py laporan.md   # isi laporan / ringkasan
  python3 tools/cek_bahasa.py -            # baca dari stdin

Keluaran JSON: ok (tidak ada temuan "wajib"), temuan[{tingkat, aturan, teks, saran}].
"""
from __future__ import annotations

import html as htmlmod
import json
import re
import sys
from pathlib import Path

FRASA = [  # (regex, saran, tingkat)
    (r"\bterjadi (sebuah )?kesalahan\b", "Sebut apa yang gagal + sebab + langkah pulih", "wajib"),
    (r"\bsomething went wrong\b|\ban error occurred\b", "Tulis dalam Bahasa Indonesia: [apa gagal]. [sebab]. [langkah].", "wajib"),
    (r"\bklik di ?sini\b|\bclick here\b", "Tautan deskriptif: sebut tujuannya", "wajib"),
    (r"\b(lorem ipsum|todo|fixme|undefined|NaN|\[object Object\])\b", "Teks placeholder/teknis bocor ke tampilan", "wajib"),
    (r"\bapakah anda yakin\b", "Judul = pertanyaan tindakan spesifik (\"Hapus kontak ini?\") + akibatnya", "wajib"),
    (r"\bno data\b|\bdata tidak ditemukan\b", "Empty state: jelaskan keadaannya + yang bisa dilakukan", "saran"),
    (r"\bdengan hormat\b|\bdemikian (laporan|disampaikan|informasi)\b|\bmohon untuk dapat\b|\batas perhatian(nya)?\b",
     "Bahasa surat dinas — buang, tutup dengan langkah berikutnya", "wajib"),
    (r"\bdalam rangka\b|\badapun\b|\byang mana\b|\buntuk melakukan\b|\btelah dilakukan\b|\bperlu diketahui bahwa\b|"
     r"\bpada dasarnya\b|\bdapat dilihat bahwa\b|\bsebagai berikut\b", "Kata pengisi — buang/ringkas", "saran"),
    (r"\bmelakukan (pengecekan|pengiriman|penginputan|pembaruan|penghapusan|analisa|analisis)\b",
     "Pakai kata kerja langsung (mengecek, mengirim, memperbarui, …)", "saran"),
    (r"\bsangat \w+ sekali\b|\bagar supaya\b|\bdemi untuk\b|\bpara \w+-\w+\b", "Pleonasme", "wajib"),
    (r"!{2,}", "Tanda seru berlebihan", "wajib"),
    (r"\banalisa\b", "Baku: analisis", "saran"),
]
TOMBOL_GENERIK = {"ok", "oke", "submit", "proses", "ya", "yes", "kirim data", "klik", "go", "lanjut aja"}
TEKNIS = re.compile(r"\b[a-z]+(?:_[a-z0-9]+)+\b|\b[a-z]+[A-Z][a-zA-Z]+\b|\bnull\b")


def teks_tampil(src: str) -> tuple[str, list[str]]:
    src = re.sub(r"<(script|style|template|svg)\b.*?</\1>", " ", src, flags=re.S | re.I)
    src = re.sub(r"<!--.*?-->", " ", src, flags=re.S)
    tombol = [htmlmod.unescape(re.sub(r"<[^>]+>", " ", b)).strip()
              for b in re.findall(r"<button\b[^>]*>(.*?)</button>", src, flags=re.S | re.I)]
    teks = re.sub(r"<(br|/p|/div|/h\d|/li|/tr|/td|/th|/button|/label|/span)\b[^>]*>", "\n", src, flags=re.I)
    teks = htmlmod.unescape(re.sub(r"<[^>]+>", " ", teks))
    return teks, [re.sub(r"\s+", " ", t) for t in tombol if t.strip()]


def teks_md(src: str) -> tuple[str, list[str]]:
    src = re.sub(r"```.*?```", " ", src, flags=re.S)   # blok kode bukan teks pembaca
    src = re.sub(r"`[^`]*`", " ", src)
    src = re.sub(r"\]\([^)]*\)", "]", src)              # URL tautan
    return src, []


def periksa(src: str, jenis: str) -> dict:
    teks, tombol = teks_tampil(src) if jenis == "html" else teks_md(src)
    temuan = []
    add = lambda t, a, x, s: temuan.append({"tingkat": t, "aturan": a, "teks": x[:160], "saran": s})  # noqa: E731
    for rx, saran, tingkat in FRASA:
        for m in re.finditer(rx, teks, flags=re.I):
            a, b = max(0, m.start() - 40), min(len(teks), m.end() + 40)
            add(tingkat, "frasa", re.sub(r"\s+", " ", teks[a:b]).strip(), saran)
    for t in tombol:
        kata = [k for k in re.findall(r"[A-Za-zÀ-ÿ]+", t)]
        if t.lower().strip() in TOMBOL_GENERIK:
            add("wajib", "tombol generik", t, "Tombol = kata kerja + objek (\"Simpan catatan\")")
        elif len(kata) >= 2 and all(k[0].isupper() for k in kata) and not t.isupper():
            add("wajib", "tombol Title Case", t, "Huruf kapital gaya kalimat: \"" + t[0] + t[1:].lower() + "\"")
        if len(t) > 25:
            add("saran", "tombol panjang", t, "≤ 25 karakter, 1–3 kata")
    for m in re.finditer(r"^#{1,4}\s+(.+)$", teks, flags=re.M):   # judul markdown Title Case
        kata = re.findall(r"[A-Za-zÀ-ÿ]{3,}", m.group(1))
        if len(kata) >= 3 and all(k[0].isupper() for k in kata):
            add("saran", "judul Title Case", m.group(1), "Gaya kalimat: kapital hanya awal & nama diri")
    for kal in re.split(r"(?<=[.!?])\s+|\n+", teks):
        kal = kal.strip(" -*•|#>")
        n = len(re.findall(r"[A-Za-zÀ-ÿ0-9]+", kal))
        if n > 25:
            add("wajib" if n > 35 else "saran", "kalimat panjang", kal, f"{n} kata — pecah (ideal 8–14, maks 25)")
    for m in set(TEKNIS.findall(teks)):
        if m.lower() in {"whatsapp", "autoaudit", "iphone", "youtube", "linkedin", "tiktok", "flexiblepdf"}:
            continue
        add("wajib", "nama teknis tampil", m, "Ganti label manusia (\"last_followup_at\" → \"Follow-up terakhir\")")
    anda = re.search(r"\bAnda\b", teks)
    kamu = re.search(r"\b(kamu|kau)\b", teks, flags=re.I)
    if anda and kamu:
        add("wajib", "sapaan campur", "Anda + kamu", "Pilih satu sapaan per dokumen")
    return {"ok": not any(t["tingkat"] == "wajib" for t in temuan),
            "jumlah": {"wajib": sum(t["tingkat"] == "wajib" for t in temuan), "saran": sum(t["tingkat"] == "saran" for t in temuan)},
            "temuan": temuan}


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    p = sys.argv[1]
    src = sys.stdin.read() if p == "-" else Path(p).read_text()
    jenis = "html" if p.lower().endswith((".html", ".htm")) or (p == "-" and "<" in src[:500]) else "md"
    print(json.dumps(periksa(src, jenis), ensure_ascii=False, indent=1))
