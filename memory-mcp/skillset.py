"""Skill buatan agen: skills/<nama>/SKILL.md, dipakai bersama Rina (Claude Code) & Budi (Codex), di-git."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(os.environ.get("KANTOR_ROOT") or Path(__file__).resolve().parent.parent)
SKILLS = ROOT / "skills"
def _links() -> list[Path]:
    """Folder skill tiap agen di laptop ini: Claude Code → .claude/skills, Codex → .agents/skills."""
    import instansi
    return [ROOT / "karyawan" / a["slug"] / (".claude" if a.get("runtime") == "claude" else ".agents") / "skills"
            for a in instansi.agen()]


def tautkan(src: Path, link: Path) -> None:
    """Symlink; di Windows tanpa Developer Mode symlink ditolak → salin foldernya."""
    try:
        link.symlink_to(src)
    except OSError:
        shutil.copytree(src, link, dirs_exist_ok=True)


def tautkan_semua() -> int:
    """Pastikan setiap skill di skills/ tertaut ke semua agen (dipakai setelah pull-github / pasang)."""
    n = 0
    for base in _links():
        base.mkdir(parents=True, exist_ok=True)
        for d in sorted(SKILLS.iterdir()):
            link = base / d.name
            if (d / "SKILL.md").exists() and not (link.is_symlink() or link.exists()):
                tautkan(d, link)
                n += 1
    return n
PROTECTED = {"kantor-prompt-engineer", "sqlite-data-whatsapp", "laporan-pdf", "format-laporan-pdf-autoaudit", "dashboard-crm-html", "markasui-lokal", "ux-writing-id"}  # inti: ubah hanya atas arahan PM


def _git(*a):
    # Skill tercatat di repo mesin (root, tersambung ke GitHub tim). Tanpa repo → lewati diam-diam.
    return subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True)


def simpan(mem, nama: str, deskripsi: str, isi: str, alasan: str = "", task_ref: str = "",
           arahan_pm: bool = False) -> dict:
    nama = re.sub(r"[^a-z0-9-]+", "-", nama.lower()).strip("-")[:60]
    if not nama or len(deskripsi) < 40:
        raise ValueError("nama wajib & deskripsi minimal 40 karakter (sebut KAPAN skill dipakai).")
    if nama in PROTECTED and not arahan_pm:
        raise PermissionError(f"Skill inti '{nama}' hanya boleh diubah atas arahan PM (arahan_pm=true + alasan).")
    d = SKILLS / nama
    baru = not (d / "SKILL.md").exists()
    d.mkdir(parents=True, exist_ok=True)
    body = isi.strip()
    if body.startswith("---"):  # buang frontmatter kiriman agen; kita tulis yang konsisten
        body = body.split("---", 2)[-1].strip()
    desc = deskripsi.replace("\n", " ").strip()
    (d / "SKILL.md").write_text(f"---\nname: {nama}\ndescription: {desc}\n---\n\n{body}\n")
    for base in _links():
        base.mkdir(parents=True, exist_ok=True)
        link = base / nama
        if not (link.is_symlink() or link.exists()):
            tautkan(SKILLS / nama, link)
    if (ROOT / ".git").exists():
        _git("add", "-A", "--", f"skills/{nama}")
        _git("-c", "user.name=Kantor AI", "-c", f"user.email={mem.agent}@kantor-ai.local", "commit", "-qm",
             f"[{task_ref or '-'}] {'tambah' if baru else 'perbarui'} skill {nama} ({mem.agent}): {alasan[:80]}",
             "--", f"skills/{nama}")
    mem.log_event(f"Skill '{nama}' {'dibuat' if baru else 'diperbarui'}: {alasan or desc[:120]}", task_ref, "skill")
    try:
        mem._notify_discord("diskusi-tim", f"🧠 {mem.agent.capitalize()} {'bikin skill baru' if baru else 'update skill'} "
                                           f"**{nama}** — {alasan or desc[:150]}")
    except Exception:
        pass
    return {"skill": nama, "status": "dibuat" if baru else "diperbarui", "path": str(d / "SKILL.md"),
            "catatan": "Aktif untuk semua agen di laptop ini mulai sesi berikutnya."}


def daftar() -> list[dict]:
    out = []
    for f in sorted(SKILLS.glob("*/SKILL.md")):
        m = re.search(r"^description:\s*(.+)$", f.read_text(), re.M)
        out.append({"nama": f.parent.name, "deskripsi": (m.group(1) if m else "")[:200],
                    "inti": f.parent.name in PROTECTED})
    return out
