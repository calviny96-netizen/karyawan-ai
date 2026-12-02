#!/usr/bin/env python3
"""kantor-agen (jalan di LAPTOP karyawan, otomatis di belakang layar).

Tiap 60 detik:
  1. lapor ke server bahwa laptop ini online (detak). Kalau detak berhenti > 5 menit, server yang berkomentar
     di kartu: "gagal diproses karena laptop offline", lalu mengabari lagi saat online.
  2. ambil komentar Notion baru untuk bot di laptop ini (token bot pribadinya), lalu bangunkan bot lewat T3.

Jalankan manual (tes): python3 hub/agen.py --sekali
"""
from __future__ import annotations

import json
import platform
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "memory-mcp"))
sys.path.insert(0, str(ROOT / "hub"))
import instansi  # noqa: E402
import klien  # noqa: E402

JEDA = 60


if sys.stdout is None:  # dijalankan pythonw (Task Scheduler Windows)
    (ROOT / "data" / "log").mkdir(parents=True, exist_ok=True)
    sys.stdout = sys.stderr = open(ROOT / "data" / "log" / "agen.log", "a", encoding="utf-8", buffering=1)


def log(*a) -> None:
    print(time.strftime("[%Y-%m-%d %H:%M:%S]"), *a, flush=True)


def bangunkan(slug: str, alasan: str) -> bool:
    url = instansi.webhook(slug)
    if not url:
        log("⚠️  webhook T3 belum diisi untuk", slug)
        return False
    try:
        req = urllib.request.Request(url, method="POST", headers={"Content-Type": "application/json", "User-Agent": "kantor-ai/1"},
                                     data=json.dumps({"agent": slug, "alasan": alasan}).encode())
        urllib.request.urlopen(req, timeout=20).read()
        return True
    except Exception as e:
        log("⚠️  webhook", slug, repr(e)[:200])
        return False


def putaran(mem) -> None:
    try:
        klien.detak({"host": platform.node(), "os": platform.system(), "bot": ",".join(instansi.slugs())})
    except klien.HubError as e:
        log("⚠️  server kantor tidak terjangkau:", str(e)[:200])
        return  # tanpa internet, komentar juga tidak bisa diambil
    import komentar
    for slug in instansi.slugs():
        try:
            baru = komentar.poll(mem, slug)
        except Exception as e:
            log("⚠️  komentar", slug, repr(e)[:200])
            continue
        if baru:
            log("💬", slug, f"{len(baru)} komentar baru")
            bangunkan(slug, f"{len(baru)} komentar Notion baru")
        elif (sisa := komentar.belum_dibalas(mem, slug)):  # SETIAP komentar wajib dijawab: bangunkan lagi
            log("💬", slug, f"{sisa} komentar belum dibalas, dibangunkan lagi")
            bangunkan(slug, f"{sisa} komentar Notion belum dibalas")


def main(sekali: bool = False) -> None:
    from memory_core import Memory
    mem = Memory(agent="pm")
    log(f"🟢 kantor-agen menyala · bot: {', '.join(instansi.slugs())}")
    while True:
        putaran(mem)
        if sekali:
            return
        time.sleep(JEDA)


if __name__ == "__main__":
    main(sekali="--sekali" in sys.argv)
