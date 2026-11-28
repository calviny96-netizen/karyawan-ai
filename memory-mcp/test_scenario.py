#!/usr/bin/env python3
"""Uji skenario inti: agen tidak boleh bertanya ulang hal yang sudah dijawab PM.

Jalankan:  python3 memory-mcp/test_scenario.py   (memakai DB sementara, tidak menyentuh data asli)
"""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

os.environ["KANTOR_INSTANSI"] = "/nonexistent/instansi.json"  # konfigurasi lama (tanpa kunci Assigned By)
os.environ["KARYAWAN_DISCORD"] = "0"  # tes tidak boleh mengirim ke Discord sungguhan

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from memory_core import Memory  # noqa: E402

ok = True


def check(label, cond, detail=""):
    global ok
    print(("✅" if cond else "❌"), label, ("" if cond else f"\n   {detail}"))
    ok &= bool(cond)


tmp = tempfile.mkdtemp()
db = os.path.join(tmp, "test.db")
mem = Memory(db, agent="rina")

# --- Tugas 1: Rina bertanya, PM menjawab -------------------------------------
mem.start_task("NT-14", "Endpoint export laporan penjualan", "Buat API export laporan ke CSV")
r = mem.ask_pm("Format tanggal di API export pakai ISO 8601 atau dd/mm/yyyy?", "NT-14")
check("Pertanyaan baru → PERLU_DITANYAKAN", r["status"] == "PERLU_DITANYAKAN", r)
qid = r["question_id"]
mem.record_answer(qid, "Pakai ISO 8601 (YYYY-MM-DD) untuk semua API.")
mem.record_decision("format tanggal API", "Semua tanggal di API memakai ISO 8601", task_ref="NT-14")
mem.set_pm_preference("ukuran_pr", "kecil, maksimal ~300 baris, wajib ada test")
mem.finish_task("NT-14", "Endpoint /reports/export selesai, CSV dengan tanggal ISO",
                files="src/api/report.ts, src/lib/date.ts", commits="a1b2c3")

# --- Tugas 2 (mirip): Rina TIDAK boleh bertanya lagi -------------------------
s = mem.start_task("NT-21", "Endpoint export laporan stok", "API export stok gudang ke CSV")
ctx = s["context"]
check("start_task menemukan tugas mirip NT-14",
      any(t["ref"] == "NT-14" for t in ctx["tugas_mirip"]), ctx)
check("start_task membawa keputusan format tanggal",
      any("ISO" in d["keputusan"] for d in ctx["keputusan_terkait"]), ctx)
check("start_task membawa preferensi PM", "ukuran_pr" in ctx["profil_pm"], ctx)

r2 = mem.ask_pm("Untuk export stok, format tanggalnya ISO 8601 atau dd/mm/yyyy?", "NT-21")
check("Pertanyaan serupa → SUDAH_DIJAWAB (tidak bertanya ulang)",
      r2["status"] == "SUDAH_DIJAWAB", json.dumps(r2, ensure_ascii=False, indent=1))

r3 = mem.ask_pm("tanggal pakai format apa ya di API?", "NT-21")
check("Parafrase longgar → SUDAH/MUNGKIN_SUDAH_DIJAWAB",
      r3["status"] in ("SUDAH_DIJAWAB", "MUNGKIN_SUDAH_DIJAWAB"), json.dumps(r3, ensure_ascii=False, indent=1))

# --- Pertanyaan yang memang baru tetap boleh ditanyakan ----------------------
r4 = mem.ask_pm("Apakah export stok perlu dibatasi hanya untuk role admin gudang?", "NT-21")
check("Pertanyaan baru yang berbeda → PERLU_DITANYAKAN", r4["status"] == "PERLU_DITANYAKAN", r4)

# --- force tanpa alasan ditolak ----------------------------------------------
r5 = mem.ask_pm("Format tanggal ISO atau dd/mm/yyyy?", force=True)
check("force=true tanpa reason → DITOLAK", r5["status"] == "DITOLAK", r5)

# --- Keputusan yang diganti tidak muncul lagi --------------------------------
old = mem.db.execute("SELECT id FROM decisions WHERE topic='format tanggal API'").fetchone()[0]
mem.record_decision("format tanggal API", "Tanggal API memakai epoch milliseconds", supersedes_id=old)
rec = mem.recall("format tanggal API", kinds=["decision"])
check("Keputusan lama yang diganti tidak dipakai lagi",
      all("ISO" not in d["keputusan"] for d in rec) and any("epoch" in d["keputusan"] for d in rec), rec)

# --- Hook CLI ---------------------------------------------------------------
out = subprocess.run(
    [sys.executable, str(HERE / "cli.py"), "hook-context"],
    input=json.dumps({"prompt": "Kerjakan tugas NT-30: endpoint export laporan pelanggan ke CSV"}),
    capture_output=True, text=True, env={**os.environ, "KARYAWAN_DB": db},
)
check("Hook menyisipkan konteks tugas mirip", "NT-14" in out.stdout, out.stdout + out.stderr)

# --- MCP server via JSON-RPC stdio --------------------------------------------
msgs = [
    {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
    {"jsonrpc": "2.0", "method": "notifications/initialized"},
    {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
    {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
     "params": {"name": "ask_pm", "arguments": {"question": "format tanggal API export ISO 8601?"}}},
]
p = subprocess.run([sys.executable, str(HERE / "server.py")],
                   input="\n".join(json.dumps(m) for m in msgs) + "\n",
                   capture_output=True, text=True, env={**os.environ, "KARYAWAN_DB": db, "AGENT_NAME": "rina"})
resp = [json.loads(l) for l in p.stdout.splitlines() if l.strip()]
check("MCP initialize + tools/list", len(resp) == 3 and len(resp[1]["result"]["tools"]) == 21, p.stdout + p.stderr)

# --- Digest konsolidasi --------------------------------------------------------
d = mem.daily_digest(24)
check("daily_digest berisi tugas & tanya-jawab hari ini",
      len(d["tugas"]) >= 2 and len(d["tanya_jawab"]) >= 2 and d["semua_keputusan_aktif"], d.keys())
check("MCP tools/call ask_pm bekerja", resp and "status" in resp[-1]["result"]["content"][0]["text"], p.stdout)

# --- Listener Discord (dengan Discord palsu) ---------------------------------
sys.path.insert(0, str(HERE.parent / "discord"))
import listener  # noqa: E402


class FakeDC:
    def __init__(self):
        self.reacts, self.replies = [], []

    def react(self, ch, msg, emoji="✅"):
        self.reacts.append(msg)

    def reply(self, ch, msg, content):
        self.replies.append(content)


q = mem.ask_pm("Apakah export stok boleh diakses role gudang tanpa approval manager?", "NT-21")
mem.db.execute("UPDATE questions SET discord_msg_id='9001' WHERE id=?", (q["question_id"],))
mem.db.commit()
dc = FakeDC()
user = {"id": "42", "username": "calvin"}
r1 = listener.handle({"id": "1", "author": user, "content": "Boleh, tanpa approval.",
                      "message_reference": {"message_id": "9001"}}, mem, dc, "c", {"777"})
check("Listener: reply ke pesan bot → jawaban tersimpan",
      r1 and mem.get_question(q["question_id"])["status"] == "answered" and dc.reacts == ["1"], (r1, dc.__dict__))

q2 = mem.ask_pm("Batas maksimal baris export stok berapa ribu?", "NT-21")
r2 = listener.handle({"id": "2", "author": user, "content": f"Q-{q2['question_id']}: maksimal 50 ribu baris"},
                     mem, dc, "c", {"777"})
check("Listener: format 'Q-<id>: jawaban' → tersimpan tanpa prefix",
      r2 and mem.get_question(q2["question_id"])["answer"] == "maksimal 50 ribu baris", mem.get_question(q2["question_id"]))
r3 = listener.handle({"id": "3", "author": {"id": "777", "bot": True}, "content": "Q-1: dari bot"}, mem, dc, "c", {"777"})
r4 = listener.handle({"id": "4", "author": user, "content": "ngobrol biasa"}, mem, dc, "c", {"777"})
check("Listener: abaikan pesan bot & obrolan biasa", r3 is None and r4 is None, (r3, r4))
r5 = mem.ask_pm("Untuk export stok, apakah perlu approval manager untuk role gudang?", "NT-30")
check("Jawaban dari Discord dipakai agen berikutnya", r5["status"] in ("SUDAH_DIJAWAB", "MUNGKIN_SUDAH_DIJAWAB"), r5)

print("\nSEMUA LULUS ✅" if ok else "\nADA YANG GAGAL ❌")
sys.exit(0 if ok else 1)
