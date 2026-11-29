#!/usr/bin/env python3
"""Uji Tahap 3 dengan server Notion TIRUAN + folder lokal pengganti Drive (tidak menyentuh produksi)."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="kantor-test-"))
os.environ.update(KANTOR_DISCORD_GUILD="999", KANTOR_ENV_FILE=str(TMP / "tanpa.env"), KANTOR_INSTANSI=str(TMP / "tanpa-kunci.json"), KARYAWAN_DISCORD="0", KARYAWAN_DB=str(TMP / "t.db"), KANTOR_DRIVE_DIR=str(TMP / "drive"),
                  NOTION_RINA_TOKEN="tok-rina", NOTION_BUDI_TOKEN="tok-budi")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import kantor  # noqa: E402
from memory_core import Memory  # noqa: E402

TOKENS = {"tok-rina": "rina", "tok-budi": "budi"}
PID = {"Rina": "0d48fe90-c23e-4433-b84c-461ea38715eb", "Budi": "5b89490d-e375-4f56-b79b-bf12c3a914d3"}
NAME = {"Rina-Karyawan AI": PID["Rina"], "Budi-Karyawan AI": PID["Budi"]}
# Seperti server asli (27 Nov 2026): To Do → In progress → Hold / Request to Check Internal → Done.
ALLOWED = {("to do", "in progress"), ("in progress", "hold"), ("in progress", "request to check internal"),
           ("request to check internal", "done")}
RECS = {}
OWNER = "21d4bed6-e2d6-4fe5-844a-3b540458c573"   # Devina
USERS = [{"id": PID["Rina"], "name": "Rina-Karyawan AI", "username": "rina", "account_type": "bot"},
         {"id": PID["Budi"], "name": "Budi-Karyawan AI", "username": "budi", "account_type": "bot"},
         {"id": OWNER, "name": "Devina", "username": "devina", "account_type": "human"},
         {"id": "fad9ccc8-bb89-4dd9-9b62-cfbdb8e42256", "name": "Rusdi - Karyawan AI", "username": "rusdi",
          "account_type": "human"}]
COMMENTS = []
UPDATES = []


def rec(rid, ref, judul, assignee, prio, status="To Do", due=None, upd="2026-11-27T01:00:00Z"):
    RECS[rid] = {"id": rid, "task_ref": ref, "url": f"https://x/r/{rid}", "updated_at": upd,
                 "fields": {"Prompt Name": judul, "Handled By": [PID[assignee]], "Priority": prio, "Status": status,
                            "Assigned By": ["21d4bed6-e2d6-4fe5-844a-3b540458c573"], "Due Date": {"start": due} if due else None, "Pengumpulan Hasil": None},
                 "briefing": {"format": "plain_text", "text": f"Brief {ref}: Kerjakan {judul}."},
                 "description": {"format": "plain_text", "text": ""}}


rec("a1", "PR-1", "Landing page", "Rina", "Low")
rec("a2", "PR-2", "Fix login bug", "Rina", "High", due="2026-12-05")
rec("a3", "PR-3", "Export CSV", "Rina", "High", due="2026-12-01")
rec("a4", "PR-4", "Riset payment gateway", "Budi", "Medium")
rec("a6", "PR-6", "Catatan saja", "Rina", "High", status="Notes")
rec("a5", "PR-5", "Sudah selesai", "Rina", "High", status="Done")


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b)

    def err(self, code, c, m):
        self.send(code, {"ok": False, "error": {"code": c, "message": m}})

    def do_POST(self):
        who = TOKENS.get(self.headers.get("Authorization", "").removeprefix("Bearer "))
        if not who:
            return self.err(401, "invalid_token", "token")
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        m = self.path.rsplit("/", 1)[-1]
        me = PID[who.capitalize()]
        if m == "users.list":
            return self.send(200, {"ok": True, "data": {"users": USERS}})
        if m == "comments.create":
            c = {"id": f"c{len(COMMENTS) + 1:035d}", "recordId": body["recordId"], "body": body["body"],
                 "parentId": body.get("parentId"), "author_id": me, "author_type": "bot",
                 "created_at": f"2026-11-29T10:{len(COMMENTS):02d}:00.000Z",
                 "mention_ids": __import__("re").findall(r"@\[user:([0-9a-f-]{36})\]", body["body"])}
            c["updated_at"] = c["created_at"]
            COMMENTS.append(c)
            return self.send(200, {"ok": True, "data": c})
        if m == "comments.list":
            out = [c for c in COMMENTS if c["created_at"] >= body["updated_since"]
                   and (me in RECS.get(c["recordId"], {}).get("fields", {}).get("Handled By", [])
                        or any(me in x["mention_ids"] for x in COMMENTS if x["recordId"] == c["recordId"]))]
            return self.send(200, {"ok": True, "data": {"comments": out, "next_cursor": None}})
        if m == "records.list":
            st = [s.lower() for s in body["filter"].get("status") or []]
            hb = {NAME[x] for x in body["filter"]["handled_by"]}
            out = [{k: v for k, v in r.items() if k not in ("description", "briefing")} for r in RECS.values()
                   if hb & set(r["fields"]["Handled By"]) and (not st or r["fields"]["Status"].lower() in st)]
            return self.send(200, {"ok": True, "data": {"records": out, "next_cursor": None}})
        r = RECS.get(body.get("id"))
        if not r:
            return self.err(404, "not_found", "record")
        if m == "records.get":
            return self.send(200, {"ok": True, "data": r})
        if m == "records.update":
            f = body["fields"]
            if "Status" in f and (r["fields"]["Status"].lower(), f["Status"].lower()) not in ALLOWED:
                return self.err(409, "invalid_transition", f"{r['fields']['Status']} → {f['Status']}")
            if "Status" in f and f["Status"].lower() in ("done", "hold"):
                cid, ref = body.get("owner_command_comment_id"), body.get("owner_command_ref")
                if not cid and not ref:
                    return self.err(400, "bad_request", "Sertakan bukti perintah owner")
                if cid and not any(c["id"] == cid and c["recordId"] == r["id"] and c["author_id"] == OWNER
                                   for c in COMMENTS):
                    return self.err(400, "bad_request", "Komentar harus berasal dari owner kartu")
                if ref and not __import__("re").match(r"^https://discord\.com/channels/\d+/\d+/\d+$", ref):
                    return self.err(400, "invalid_input", "owner_command_ref")
            UPDATES.append(body)
            r["fields"].update(f)
            r["updated_at"] = "2026-11-27T02:00:00Z"
            return self.send(200, {"ok": True, "data": {"id": r["id"], "updated_at": r["updated_at"]}})
        self.err(404, "NOT_FOUND", "Method tidak dikenal")


srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
os.environ["KANTOR_NOTION_URL"] = f"http://127.0.0.1:{srv.server_port}"

ok = fail = 0


def check(name, cond, info=""):
    global ok, fail
    ok, fail = ok + bool(cond), fail + (not cond)
    print(("✅" if cond else "❌"), name, "" if cond else info)


rina, budi = Memory(agent="rina"), Memory(agent="budi")

q = kantor.antrean("rina")
check("antrean: High dulu, deadline terdekat dulu, Done tidak ikut",
      [t["task_ref"] for t in q["to_do_urut_prioritas"]] == ["PR-3", "PR-2", "PR-1"], q)
check("budi hanya lihat tugas Budi", [t["task_ref"] for t in kantor.antrean("budi")["to_do_urut_prioritas"]] == ["PR-4"])

t = kantor.ambil(rina, "rina")
check("ambil otomatis PR-3", t["task_ref"] == "PR-3", t)
check("status → In progress", RECS["a3"]["fields"]["Status"] == "In progress")
check("folder Drive bernama ID tugas", (TMP / "drive" / "rina" / "PR-3").is_dir())
check("Pengumpulan Hasil diisi link folder", RECS["a3"]["fields"]["Pengumpulan Hasil"] == t["folder_drive"])
check("brief markdown terbaca", "Brief PR-3" in t["brief"])
check("tugas tercatat di ingatan", "PR-3" in json.dumps(rina.recall("Export CSV"), ensure_ascii=False))

t2 = kantor.ambil(rina, "rina", "a3")
check("ambil dengan record_id → lanjutkan PR-3", t2["task_ref"] == "PR-3", t2)
t2b = kantor.ambil(rina, "rina")
check("PR-3 sedang dipegang sesi (lock) → sesi lain ambil PR-2", t2b["task_ref"] == "PR-2", t2b)
(Path(t2b["folder_kerja_lokal"]) / ".lock").unlink()
check("tugas Done ditolak", kantor.ambil(rina, "rina", "a5")["status"] == "DILEWATI")
check("tugas Notes ditolak", kantor.ambil(rina, "rina", "a6")["status"] == "DILEWATI")

hasil = Path(t["folder_kerja_lokal"]) / "export.py"
hasil.write_text("print('csv')\n")
k = kantor.kumpulkan(rina, "rina", "a3", [str(hasil)], "- Export CSV selesai\n- Pakai ISO 8601")
check("file terupload ke folder Drive", (TMP / "drive" / "rina" / "PR-3" / "export.py").exists())
check("ringkasan ikut terupload", (TMP / "drive" / "rina" / "PR-3" / "RINGKASAN.md").exists())
check("status → Request to Check Internal", RECS["a3"]["fields"]["Status"] == "Request to Check Internal", k)
check("kumpulkan → komentar '@[user:owner] … siap dicek' di kartu", k.get("komentar_notion")
      and COMMENTS[-1]["recordId"] == "a3" and COMMENTS[-1]["body"].startswith(f"@[user:{OWNER}]")
      and "siap dicek" in COMMENTS[-1]["body"], COMMENTS[-1:])
try:
    kantor.Notion("rina").update("a3", {"Status": "Done"})
    check("agen tidak boleh memindah ke Done", False)
except kantor.NotionError as e:
    check("agen tidak boleh memindah ke Done", e.code == "khusus_pm")

t3 = kantor.ambil(rina, "rina")
check("PR-3 sudah dikumpulkan (status tertahan) tidak dikerjakan ulang → PR-2", t3["task_ref"] == "PR-2", t3)
b = kantor.butuh_info(rina, "rina", "a2", "Bug login terjadi di browser apa saja?", "perlu reproduksi")
check("pertanyaan memblokir → status tetap, komentar mention owner", b["status"] == "PERLU_DITANYAKAN"
      and RECS["a2"]["fields"]["Status"] == "In progress" and b.get("komentar_notion")
      and f"@[user:{OWNER}]" in COMMENTS[-1]["body"] and COMMENTS[-1]["recordId"] == "a2", b)
t4 = kantor.ambil(rina, "rina")
check("tugas yang menunggu PM dilewati → ambil PR-1", t4["task_ref"] == "PR-1", t4)
rina.record_answer(b["question_id"], "Safari dan Chrome iOS")
b2 = kantor.butuh_info(rina, "rina", "a1", "Bug login terjadi di browser apa saja?")
check("pertanyaan sama tidak ditanya ulang", b2["status"] == "SUDAH_DIJAWAB", b2)

try:
    kantor.ambil(budi, "budi", "a1")
    check("budi tidak bisa ambil tugas Rina", False)
except kantor.NotionError as e:
    check("budi tidak bisa ambil tugas Rina", e.code == "bukan_tugasmu")

# ── keputusan PM: done / hold / lanjut / revisi ──
ALLOWED |= {("request to check internal", "hold"), ("hold", "in progress"), ("request to check internal", "revision"),
            ("revision", "in progress")}
def pm(isi, konteks="", bot=False):
    r = rina.record_pm_message("rina", "111", "laporan", str(9000 + len(rina.db.execute("SELECT id FROM pm_messages").fetchall())), "Calvin", isi, konteks, [], "",
                               dari_bot=bot, author_id="b1" if bot else "")
    return r["id"] if isinstance(r, dict) and "id" in r else rina.db.execute("SELECT max(id) FROM pm_messages").fetchone()[0]
p1 = kantor.putuskan(rina, "rina", "a3", "done", pm("oke mantap"))
check("'oke' tanpa menyebut kartu → konfirmasi dulu, tidak dipindah",
      p1["status"] == "KONFIRMASI_DULU" and RECS["a3"]["fields"]["Status"] == "Request to Check Internal", p1)
p2 = kantor.putuskan(rina, "rina", "a3", "done", pm("oke mantap", konteks="📝 Laporan Rina untuk **PR-3**"))
check("'oke' sebagai balasan laporan PR-3 → Done", p2["status"] == "OK" and RECS["a3"]["fields"]["Status"] == "Done", p2)
check("Done dari Discord menyertakan permalink owner_command_ref",
      UPDATES[-1].get("owner_command_ref", "").startswith("https://discord.com/channels/"), UPDATES[-1:])
try:
    kantor.putuskan(rina, "rina", "a3", "done", pm("PR-3 oke", bot=True))
    check("bot lain tidak bisa memerintah Done", False)
except PermissionError:
    check("bot lain tidak bisa memerintah Done", True)
RECS["a1"]["fields"]["Status"] = "Request to Check Internal"
p3 = kantor.putuskan(rina, "rina", "a1", "hold", pm("PR-1 hold dulu ya"))
check("PM bilang hold → Hold", p3["status"] == "OK" and RECS["a1"]["fields"]["Status"] == "Hold", p3)
p4 = kantor.putuskan(rina, "rina", "a1", "lanjut", pm("PR-1 lanjut"))
check("PM bilang lanjut → In progress", p4["status"] == "OK" and RECS["a1"]["fields"]["Status"] == "In progress", p4)
RECS["a1"]["fields"]["Status"] = "Request to Check Internal"
p5 = kantor.putuskan(rina, "rina", "a1", "revisi", pm("PR-1 judulnya kurang tegas, revisi ya"))
check("feedback PM → Revision lalu langsung In progress", p5["status"] == "OK"
      and RECS["a1"]["fields"]["Status"] == "In progress", p5)
p6 = kantor.putuskan(rina, "rina", "a1", "done", pm("PR-1 oke"))
check("Done hanya dari Request to Check Internal", p6["status"] == "TIDAK_SESUAI", p6)

import shutil  # noqa: E402
for ref in ("PR-1", "PR-2", "PR-3"):
    shutil.rmtree(kantor.ROOT / "karyawan" / "rina" / "workspace" / ref, ignore_errors=True)
srv.shutdown()
print(f"\n{ok} lulus, {fail} gagal")
sys.exit(1 if fail else 0)
