#!/usr/bin/env python3
"""CLI Memori Kantor AI.

  python3 cli.py hook-context            # dipakai hook UserPromptSubmit Claude Code (baca JSON dari stdin)
  python3 cli.py context "teks tugas"    # lihat konteks yang akan disisipkan
  python3 cli.py pending                 # pertanyaan agen yang belum dijawab PM
  python3 cli.py answer 3 "jawaban..."   # PM menjawab pertanyaan Q-3 dari terminal
  python3 cli.py pref key "value"        # PM mengisi preferensi
  python3 cli.py show                    # ringkasan isi memori
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from memory_core import Memory, dumps  # noqa: E402


def hook_context() -> None:
    # Hook tidak boleh pernah menggagalkan prompt: semua error ditelan.
    try:
        data = json.load(sys.stdin)
        prompt = data.get("prompt", "")
        mem = Memory()
        cwd = str(data.get("cwd") or "")
        import instansi
        agent = next((a for a in instansi.slugs() if f"/karyawan/{a}" in cwd), "")
        if agent:  # mention PM yang belum dibalas selalu diingatkan
            n = mem.db.execute("SELECT COUNT(*) FROM pm_messages WHERE agent=? AND status='pending'",
                               (agent,)).fetchone()[0]
            if n:
                print(f"📣 Ada {n} mention PM di Discord yang belum kamu balas. Panggil pesan_pm() lalu balas "
                      "dengan balas_pm SEBELUM mengerjakan hal lain.")
        if len(prompt.strip()) < 8:
            return
        text = mem.context_text(prompt)
        if text:
            print(text)
    except Exception as e:  # pragma: no cover
        print(f"(memori tidak tersedia: {e})", file=sys.stderr)


def show(mem: Memory) -> None:
    q = mem.db.execute
    print("Tugas      :", q("SELECT COUNT(*) FROM tasks").fetchone()[0])
    print("Tanya-jawab:", q("SELECT COUNT(*) FROM questions WHERE status='answered'").fetchone()[0],
          "dijawab,", q("SELECT COUNT(*) FROM questions WHERE status='pending'").fetchone()[0], "menunggu")
    print("Keputusan  :", q("SELECT COUNT(*) FROM decisions WHERE status='active'").fetchone()[0], "aktif")
    print("Pelajaran  :", q("SELECT COUNT(*) FROM lessons").fetchone()[0])
    print("Profil PM  :", dumps(mem.pm_profile()))
    print("\nTugas terakhir:")
    for r in q("SELECT task_ref, agent, title, status, updated_at FROM tasks ORDER BY updated_at DESC LIMIT 10"):
        print(f"  {r['task_ref']:<10} {r['agent']:<6} {r['status']:<12} {r['title']}")


def main(argv: list[str]) -> None:
    if not argv:
        print(__doc__)
        return
    cmd, rest = argv[0], argv[1:]
    if cmd == "hook-context":
        return hook_context()
    mem = Memory(agent="pm")
    if cmd == "context":
        print(mem.context_text(" ".join(rest)) or "(tidak ada ingatan terkait)")
    elif cmd == "pending":
        for p in mem.pending_questions():
            print(f"Q-{p['id']} [{p['agent']}, tugas {p['task_ref'] or '-'}] {p['question']}")
    elif cmd == "answer" and len(rest) >= 2:
        print(dumps(mem.record_answer(int(rest[0].lstrip("Qq-")), " ".join(rest[1:]))))
    elif cmd == "pref" and len(rest) >= 2:
        print(dumps(mem.set_pm_preference(rest[0], " ".join(rest[1:]), "PM via CLI")))
    elif cmd == "show":
        show(mem)
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
