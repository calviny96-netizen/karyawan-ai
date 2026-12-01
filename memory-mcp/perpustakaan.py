"""Perpustakaan aset kerja berkelanjutan (per klien, berversi, di-git).

Struktur:  perpustakaan/<klien>/<nama-aset>/v<N>/<file...>   + perpustakaan/<klien>/<nama-aset>/TERBARU -> vN
Setiap simpan → commit git "[<task_ref>] <klien>/<nama> v<N>" sehingga riwayat perubahan bisa dilacak.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIB = Path(os.environ.get("KANTOR_LIB_DIR") or ROOT / "perpustakaan")
JENIS = ("skema_sqlite", "database_sqlite", "prompt", "template_pdf", "laporan_pdf", "workflow_n8n",
         "dashboard", "script", "dokumen", "lainnya")


def slug(s: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (s or "umum").lower()).strip("-")
    return s or "umum"


def _git(*args):
    return subprocess.run(["git", "-C", str(LIB), *args], capture_output=True, text=True)


def _ensure_repo():
    LIB.mkdir(parents=True, exist_ok=True)
    if not (LIB / ".git").exists():
        _git("init", "-q")
        (LIB / "README.md").write_text("# Perpustakaan aset Kantor AI\n\nJangan edit manual versi lama; "
                                       "simpan versi baru lewat tool `simpan_aset`.\n")
        (LIB / ".gitattributes").write_text("*.db binary\n*.sqlite binary\n*.pdf binary\n")
        _git("add", "-A")
        _git("-c", "user.name=Kantor AI", "-c", "user.email=kantor-ai@localhost", "commit", "-qm", "init")


def simpan(mem, nama: str, jenis: str, files: list[str], klien: str = "", deskripsi: str = "",
           kata_kunci: str = "", task_ref: str = "", link: str = "") -> dict:
    if jenis not in JENIS:
        jenis = "lainnya"
    _ensure_repo()
    reg = mem.register_asset(nama, jenis, klien, "", deskripsi, kata_kunci, link, task_ref)
    base = LIB / slug(klien) / slug(nama)
    dest = base / f"v{reg['versi']}"
    dest.mkdir(parents=True, exist_ok=True)
    copied = []
    for f in files or []:
        src = Path(f).expanduser().resolve()
        if not src.exists():
            raise FileNotFoundError(f"File tidak ada: {src}")
        target = dest / src.name
        shutil.copytree(src, target, dirs_exist_ok=True) if src.is_dir() else shutil.copy2(src, target)
        copied.append(src.name)
    (dest / "ASET.md").write_text(
        f"# {klien or 'umum'} / {nama} — v{reg['versi']}\n\n- Jenis: {jenis}\n- Tugas: {task_ref or '-'}\n"
        f"- Agen: {mem.agent}\n- Kata kunci: {kata_kunci}\n- Link: {link or '-'}\n\n{deskripsi}\n")
    latest = base / "TERBARU"
    if latest.is_symlink() or latest.exists():
        latest.unlink()
    try:
        latest.symlink_to(dest.name)
    except OSError:  # Windows tanpa izin symlink
        latest.write_text(dest.name + "\n")
    mem.db.execute("UPDATE assets SET path=? WHERE id=?", (str(dest), int(reg["id"][2:])))
    mem.db.commit()
    _git("add", "-A")
    _git("-c", "user.name=Kantor AI", "-c", f"user.email={mem.agent}@kantor-ai.local", "commit", "-qm",
         f"[{task_ref or '-'}] {slug(klien)}/{slug(nama)} v{reg['versi']} ({mem.agent})")
    return {**reg, "path": str(dest), "file": copied,
            "pesan": f"Aset tersimpan sebagai v{reg['versi']}. Tugas berikutnya untuk klien ini akan menemukannya."}


def daftar(mem, klien: str = "", query: str = "") -> dict:
    if query:
        return {"aset": mem.recall(query, kinds=["asset"], limit=15, min_score=0.15)}
    return {"aset": mem.assets(klien)}
