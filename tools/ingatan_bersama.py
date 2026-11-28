#!/usr/bin/env python3
"""Ingatan BERSAMA tim (lewat GitHub) ⇄ ingatan pribadi laptop (data/office.db).

  python3 tools/ingatan_bersama.py daftar
  python3 tools/ingatan_bersama.py ekspor --keputusan 3,4,7 [--pelajaran 1]   # admin: pilih yang berlaku untuk tim
  python3 tools/ingatan_bersama.py impor                                        # dipanggil otomatis oleh pull-github

File bersama: bersama/ingatan-tim.json (di-commit, BUKAN rahasia — jangan ekspor data klien/token).
Impor memasukkan entri tim ke ingatan lokal sebagai keputusan/pelajaran "[Tim] ..." (decided_by "Tim (GitHub)").
Entri yang berubah di GitHub → keputusan lama digantikan (supersede). Ingatan pribadi tidak pernah diekspor otomatis.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from datetime import date
from pathlib import Path

ROOT = Path(os.environ.get("KANTOR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "memory-mcp"))
import instansi  # noqa: E402
from memory_core import Memory  # noqa: E402

FILE = ROOT / "bersama" / "ingatan-tim.json"


def muat() -> dict:
    return json.loads(FILE.read_text()) if FILE.exists() else {"versi": 1, "entri": []}


def sidik(e: dict) -> str:
    return hashlib.sha1(json.dumps([e.get("topik"), e.get("isi"), e.get("alasan")], ensure_ascii=False).encode()).hexdigest()[:12]


def _tabel(mem: Memory) -> None:
    mem.db.execute("CREATE TABLE IF NOT EXISTS ingatan_tim(kunci TEXT PRIMARY KEY, jenis TEXT, local_id INTEGER, "
                   "sidik TEXT, diimpor_at TEXT)")


def ekspor(ids_kep: list[int], ids_pel: list[int]) -> None:
    mem = Memory(agent="pm")
    d = muat()
    asal = f"{instansi.owner().get('nama', 'PM')}"
    pos = {e["kunci"]: i for i, e in enumerate(d["entri"])}
    for i in ids_kep:
        r = mem.db.execute("SELECT * FROM decisions WHERE id=? AND status='active'", (i,)).fetchone()
        if not r:
            print(f"⚠️  D-{i} tidak ada / sudah digantikan — lewati")
            continue
        topik = r["topic"].removeprefix("[Tim] ")
        e = {"kunci": f"{asal.lower()}-D{i}", "jenis": "keputusan", "topik": topik, "isi": r["decision"],
             "alasan": r["rationale"] or "", "asal": asal, "tanggal": str(date.today())}
        if e["kunci"] in pos:
            d["entri"][pos[e["kunci"]]] = e
        else:
            d["entri"].append(e)
        print(f"✓ D-{i} {topik}")
    for i in ids_pel:
        r = mem.db.execute("SELECT * FROM lessons WHERE id=?", (i,)).fetchone()
        if not r:
            print(f"⚠️  L-{i} tidak ada — lewati")
            continue
        e = {"kunci": f"{asal.lower()}-L{i}", "jenis": "pelajaran", "topik": "pelajaran", "isi": r["lesson"],
             "alasan": "", "asal": asal, "tanggal": str(date.today())}
        if e["kunci"] in pos:
            d["entri"][pos[e["kunci"]]] = e
        else:
            d["entri"].append(e)
        print(f"✓ L-{i}")
    FILE.parent.mkdir(exist_ok=True)
    FILE.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n")
    print(f"→ {FILE.relative_to(ROOT)} ({len(d['entri'])} entri). Kirim ke tim: ~kirim-github.command")


def impor(diam: bool = False) -> dict:
    mem = Memory(agent="pm")
    _tabel(mem)
    asal_saya = instansi.owner().get("nama", "PM").lower()
    baru = ubah = 0
    for e in muat()["entri"]:
        if e["kunci"].startswith(asal_saya + "-"):
            continue  # ekspor dari laptop ini sendiri: sudah ada di ingatan lokal
        s = sidik(e)
        row = mem.db.execute("SELECT * FROM ingatan_tim WHERE kunci=?", (e["kunci"],)).fetchone()
        if row and row["sidik"] == s:
            continue
        if e["jenis"] == "pelajaran":
            out = mem.record_lesson(f"[Tim · {e['asal']}] {e['isi']}")
            lid = out.get("lesson_id") or out.get("id")
        else:
            out = mem.record_decision(f"[Tim] {e['topik']}", e["isi"], e.get("alasan", ""),
                                      decided_by=f"Tim (GitHub · {e['asal']})",
                                      supersedes_id=row["local_id"] if row and row["jenis"] == "keputusan" else None)
            lid = out.get("decision_id")
        mem.db.execute("INSERT OR REPLACE INTO ingatan_tim VALUES (?,?,?,?,datetime('now'))", (e["kunci"], e["jenis"], lid, s))
        mem.db.commit()
        ubah, baru = (ubah + 1, baru) if row else (ubah, baru + 1)
    if not diam:
        print(f"🧠 Ingatan tim: {baru} baru, {ubah} diperbarui.")
    return {"baru": baru, "diperbarui": ubah}


def daftar() -> None:
    for e in muat()["entri"]:
        print(f"- [{e['jenis']}] {e['topik']} ({e['asal']}, {e['tanggal']}): {e['isi'][:120]}")


if __name__ == "__main__":
    a = sys.argv[1:]
    ambil = lambda k: [int(x) for x in (a[a.index(k) + 1].split(",") if k in a else []) if x.strip()]  # noqa: E731
    if not a or a[0] == "daftar":
        daftar()
    elif a[0] == "ekspor":
        ekspor(ambil("--keputusan"), ambil("--pelajaran"))
    elif a[0] == "impor":
        impor()
    else:
        print(__doc__)
