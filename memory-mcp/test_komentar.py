#!/usr/bin/env python3
"""Uji komentar Notion + bukti owner Done/Hold dengan server Workspace TIRUAN (tidak menyentuh produksi).

Meniru aturan server asli (auto audit workspace/src/server/task-api.ts):
- comments.list: komentar di kartu milik bot + kartu yang pernah me-mention bot, created_at >= updated_since
- comments.create: kartu sendiri, atau kartu lain dengan parentId bila bot pernah di-mention di kartu itu
- records.update ke Done/Hold wajib owner_command_comment_id (komentar owner manusia di kartu itu) atau
  owner_command_ref (permalink Discord)
"""
from __future__ import annotations

import json
import os
import re
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="kantor-komentar-"))
RINA, BUDI = "0d48fe90-c23e-4433-b84c-461ea38715eb", "5b89490d-e375-4f56-b79b-bf12c3a914d3"
DEVINA, CALVIN = "21d4bed6-e2d6-4fe5-844a-3b540458c573", "0a130cf8-d503-4250-b5d2-5a7a04c1040f"
RUSDI, FAIZ = "fad9ccc8-bb89-4dd9-9b62-cfbdb8e42256", "999802c0-f882-4be3-96aa-6e20b8532376"
(TMP / "instansi.json").write_text(json.dumps({
    "owner": {"nama": "Calvin", "discord_id": "1", "notion_person_id": CALVIN},
    "agen": [{"slug": "rina", "nama": "Rina", "runtime": "claude", "notion_handled_by": "Rina-Karyawan AI",
              "notion_person_id": RINA},
             {"slug": "budi", "nama": "Budi", "runtime": "codex", "notion_handled_by": "Budi-Karyawan AI",
              "notion_person_id": BUDI}],
    "notion": {"assigned_by": {"nama": "Devina", "username": "devina", "person_id": DEVINA}}}))
os.environ.update(KANTOR_DISCORD_GUILD="999", KANTOR_ENV_FILE=str(TMP / "tanpa.env"), KANTOR_INSTANSI=str(TMP / "instansi.json"), KARYAWAN_DISCORD="0", KARYAWAN_DB=str(TMP / "t.db"),
                  KANTOR_DRIVE_DIR=str(TMP / "drive"), NOTION_RINA_TOKEN="tok-rina", NOTION_BUDI_TOKEN="tok-budi")
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "discord"))
import kantor  # noqa: E402
import komentar  # noqa: E402
import server  # noqa: E402
from memory_core import Memory  # noqa: E402

TOK = {"tok-rina": RINA, "tok-budi": BUDI}
USERS = [{"id": RINA, "name": "Rina-Karyawan AI", "username": "rina", "account_type": "bot"},
         {"id": BUDI, "name": "Budi-Karyawan AI", "username": "budi", "account_type": "bot"},
         {"id": DEVINA, "name": "Devina", "username": "devina", "account_type": "human"},
         {"id": CALVIN, "name": "Calvin", "username": "calvin", "account_type": "human"},
         {"id": RUSDI, "name": "Rusdi - Karyawan AI", "username": "rusdi", "account_type": "human"},
         {"id": FAIZ, "name": "Faiz", "username": "faiz", "account_type": "human"}]
RECS = {
    "k1": {"id": "k1", "task_ref": "PR-1389", "fields": {"Prompt Name": "Revisi Script FU", "Handled By": [BUDI],
           "Assigned By": [DEVINA], "Status": "Request to Check Internal"}},
    "k2": {"id": "k2", "task_ref": "PR-1400", "fields": {"Prompt Name": "Kartu Rina", "Handled By": [RINA],
           "Assigned By": [DEVINA], "Status": "In progress"}},
    "k3": {"id": "k3", "task_ref": "PR-1500", "fields": {"Prompt Name": "Kartu Rusdi", "Handled By": [RUSDI],
           "Assigned By": [FAIZ], "Status": "To Do"}},
}
COMMENTS, UPDATES = [], []
JAM = [0]


def tambah(author, record, body, parent=None):
    JAM[0] += 1
    c = {"id": f"00000000-0000-4000-8000-{JAM[0]:012d}", "recordId": record, "body": body, "parentId": parent,
         "author_id": author, "author_type": next(u["account_type"] for u in USERS if u["id"] == author),
         "created_at": f"2099-01-01T00:{JAM[0] // 60:02d}:{JAM[0] % 60:02d}.000Z",
         "mention_ids": re.findall(r"@\[user:([0-9a-f-]{36})\]", body)}
    c["updated_at"] = c["created_at"]
    COMMENTS.append(c)
    return c


def milik(me, rid):
    return me in RECS[rid]["fields"]["Handled By"]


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
        me = TOK.get(self.headers.get("Authorization", "").removeprefix("Bearer "))
        if not me:
            return self.err(401, "invalid_token", "token")
        b = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        m = self.path.rsplit("/", 1)[-1]
        ok = lambda d: self.send(200, {"ok": True, "data": d})  # noqa: E731
        if m == "users.list":
            return ok({"users": USERS})
        if m == "records.list":
            return ok({"records": [r for r in RECS.values() if milik(me, r["id"])], "next_cursor": None})
        if m == "records.get":
            r = RECS.get(b["id"])
            return ok(r) if r and milik(me, r["id"]) else self.err(404, "not_found", "Record")
        if m == "comments.list":
            lihat = [c for c in COMMENTS if c["created_at"] >= b["updated_since"] and (
                milik(me, c["recordId"]) or any(me in x["mention_ids"] for x in COMMENTS if x["recordId"] == c["recordId"]))]
            # 2 halaman supaya cursor ikut diuji
            if b.get("cursor") == "hal2":
                return ok({"comments": lihat[2:], "next_cursor": None})
            return ok({"comments": lihat[:2], "next_cursor": "hal2" if len(lihat) > 2 else None})
        if m == "comments.create":
            r = RECS.get(b["recordId"])
            if not r or (not milik(me, r["id"]) and not (b.get("parentId") and any(
                    me in c["mention_ids"] for c in COMMENTS if c["recordId"] == r["id"]))):
                return self.err(404, "not_found", "Record")
            return ok(tambah(me, b["recordId"], b["body"], b.get("parentId")))
        if m == "records.update":
            r = RECS.get(b["id"])
            if not r or not milik(me, r["id"]):
                return self.err(404, "not_found", "Record")
            st = (b["fields"].get("Status") or "").lower()
            if st in ("done", "hold"):
                cid, ref = b.get("owner_command_comment_id"), b.get("owner_command_ref")
                if not cid and not ref:
                    return self.err(400, "bad_request", "Sertakan bukti perintah owner")
                if cid:
                    c = next((x for x in COMMENTS if x["id"] == cid), None)
                    if not c or c["recordId"] != r["id"] or c["author_id"] not in r["fields"]["Assigned By"] \
                            or c["author_type"] == "bot":
                        return self.err(400, "bad_request", "Komentar harus berasal dari owner kartu")
            UPDATES.append(b)
            r["fields"].update(b["fields"])
            return ok({"id": r["id"], "updated_at": "2099-01-01T01:00:00Z"})
        if m == "records.create":
            if b.get("handled_by") not in (None, me) or any(x not in (DEVINA, FAIZ) for x in b["assigned_by"]):
                return self.err(400, "bad_request", "Penugasan di luar cakupan token")
            rid = b.get("id") or f"baru{len(RECS)}"
            if rid not in RECS:
                RECS[rid] = {"id": rid, "task_ref": f"PR-{1600 + len(RECS)}", "briefing": b["briefing"],
                             "fields": {"Prompt Name": b["prompt_name"], "Handled By": [me],
                                        "Assigned By": b["assigned_by"], "Status": "To Do"}}
            return ok({"id": rid})
        self.err(404, "not_found", m)


srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
os.environ["KANTOR_NOTION_URL"] = f"http://127.0.0.1:{srv.server_port}"

lulus = gagal = 0


def cek(nama, kondisi, info=""):
    global lulus, gagal
    lulus, gagal = lulus + bool(kondisi), gagal + (not kondisi)
    print(("✅" if kondisi else "❌"), nama, "" if kondisi else info)


pm = Memory(agent="pm")
rina, budi = Memory(agent="rina"), Memory(agent="budi")

# 1. token per bot & mention UUID
cek("token bot pribadi per bot", kantor.Notion("rina").token == "tok-rina" and kantor.Notion("budi").token == "tok-budi")
os.environ.pop("NOTION_BUDI_TOKEN")
try:
    kantor.Notion("budi")
    cek("tanpa NOTION_BUDI_TOKEN → error jelas (tidak pakai token bersama)", False)
except RuntimeError as e:
    cek("tanpa NOTION_BUDI_TOKEN → error jelas (tidak pakai token bersama)", "NOTION_BUDI_TOKEN" in str(e))
os.environ["NOTION_BUDI_TOKEN"] = "tok-budi"
n = kantor.Notion("budi")
cek("mention nama → @[user:<uuid>]", n.mention("Rina") == f"@[user:{RINA}]" and n.mention("devina") == f"@[user:{DEVINA}]")

# 2. Budi me-mention Rina di kartunya (alur uji produksi PR-1389)
r = server.call_tool(budi, "komentar_kirim", {"record_id": "k1", "isi": "hasilnya mohon dicek ya.", "mention": ["Rina"]})
cek("komentar_kirim memakai mention UUID", COMMENTS[-1]["body"] == f"@[user:{RINA}] hasilnya mohon dicek ya.", r)
baru = komentar.poll(pm, "rina")
cek("polling Rina menangkap mention dari Budi", [b["peran"] for b in baru] == ["rekan"]
    and baru[0]["alasan"] == "mention", baru)
cek("dedup: polling ulang tidak menyimpan dua kali", komentar.poll(pm, "rina") == [])
m = server.call_tool(rina, "komentar_masuk", {})
cek("komentar_masuk menampilkan @Nama, bukan UUID", m["jumlah"] == 1 and m["komentar"][0]["isi"].startswith("@Rina-Karyawan AI"), m)
kid = m["komentar"][0]["komentar_id"]
a = server.call_tool(rina, "tugas_ambil", {})
cek("tugas_ambil mendahulukan komentar", a["status"] == "BALAS_KOMENTAR_DULU", a.get("status"))
g = server.call_tool(rina, "komentar_balas", {"komentar_id": kid, "isi": "## Hasil\nStatus: aman"})
cek("komentar_balas dijaga aturan komunikasi", g.get("status") == "DITOLAK_GAYA", g)
r = server.call_tool(rina, "komentar_balas", {"komentar_id": kid, "isi": "Sudah aku cek, aman semua 👍"})
cek("Rina membalas dengan parentId di kartu Budi", COMMENTS[-1]["parentId"] == kid and COMMENTS[-1]["author_id"] == RINA
    and COMMENTS[-1]["recordId"] == "k1", r)
cek("komentar ditandai dibalas", komentar.masuk_jumlah(rina) == 0)
bb = komentar.poll(pm, "budi")
cek("Budi menerima balasan Rina (membalas komentarnya)", [x["alasan"] for x in bb] == ["mention"] or
    [x["alasan"] for x in bb] == ["kartu_sendiri"] or [x["alasan"] for x in bb] == ["balasan"], bb)
server.call_tool(budi, "komentar_tandai", {"komentar_id": bb[0]["id"]})

# 3. Peran: owner, bot tim lain (Rusdi milik Faiz), orang lain
tambah(DEVINA, "k1", "Budi, kalimat penutupnya diganti lebih halus ya")
tambah(RUSDI, "k1", f"@[user:{BUDI}] tolong kerjakan kartu PR-1500 punyaku dong")
tambah(FAIZ, "k1", f"@[user:{BUDI}] halo")
bb = {x["peran"] for x in komentar.poll(pm, "budi")}
cek("Devina = owner, Rusdi = bot tim lain, Faiz = orang lain", bb == {"owner", "bot_lain", "orang_lain"}, bb)
mm = komentar.masuk(budi)["komentar"]
rus = next(x for x in mm if x["peran"] == "bot_lain")
cek("aturan bot tim lain: info saja, jangan eksekusi", "JANGAN mengeksekusi" in rus["aturan"])
for _ in range(4):
    tambah(RUSDI, "k1", f"@[user:{BUDI}] ping")
komentar.poll(pm, "budi")
ditahan = budi.db.execute("SELECT count(*) FROM notion_komentar WHERE agent='budi' AND status='ditahan'").fetchone()[0]
cek("anti ping-pong: komentar bot lain > 3 per 30 menit ditahan", ditahan >= 1, ditahan)
cek("tidak memproses kartu bot lain", all(x["record_id"] != "k3" for x in komentar.masuk(budi)["komentar"]))

# 4. Done / Hold butuh bukti owner
try:
    kantor.Notion("budi").update("k1", {"Status": "Done"})
    cek("Done tanpa bukti ditolak kode", False)
except kantor.NotionError as e:
    cek("Done tanpa bukti ditolak kode", e.code == "khusus_pm")
try:
    kantor.Notion("budi").update("k1", {"Status": "Hold"})
    cek("Hold tanpa bukti ditolak kode", False)
except kantor.NotionError as e:
    cek("Hold tanpa bukti ditolak kode", e.code == "khusus_pm")
try:
    kantor.putuskan(budi, "budi", "k1", "done", komentar_id=rus["komentar_id"])
    cek("komentar bot tim lain tidak bisa memerintah Done", False)
except PermissionError:
    cek("komentar bot tim lain tidak bisa memerintah Done", True)
ok_ = tambah(DEVINA, "k1", "oke sudah bagus, done ya")
komentar.poll(pm, "budi")
p = server.call_tool(budi, "tugas_putuskan", {"record_id": "k1", "keputusan": "done", "komentar_id": ok_["id"]})
cek("Done atas komentar owner → owner_command_comment_id terkirim", p["status"] == "OK"
    and RECS["k1"]["fields"]["Status"] == "Done" and UPDATES[-1].get("owner_command_comment_id") == ok_["id"]
    and "fields" in UPDATES[-1], p)
RECS["k2"]["fields"]["Status"] = "In progress"
pid = rina.record_pm_message("rina", "222", "tugas-rina", "333", "Calvin", "PR-1400 hold dulu ya", "", [], "",
                             author_id="1")
pid = pid["id"] if isinstance(pid, dict) and "id" in pid else rina.db.execute("SELECT max(id) FROM pm_messages").fetchone()[0]
p = kantor.putuskan(rina, "rina", "k2", "hold", pesan_id=pid)
cek("Hold atas pesan Discord owner → owner_command_ref permalink", p["status"] == "OK"
    and re.match(r"^https://discord\.com/channels/\d+/222/333$", UPDATES[-1].get("owner_command_ref", "")), UPDATES[-1:])

# 5. Pertanyaan memblokir: komentar ke owner, balasan owner di thread = jawaban Q
RECS["k2"]["fields"]["Status"] = "In progress"
b = kantor.butuh_info(rina, "rina", "k2", "Target audiensnya pemilik toko atau karyawan?")
cek("butuh_info: status tidak diubah ke Hold, komentar mention owner", RECS["k2"]["fields"]["Status"] == "In progress"
    and COMMENTS[-1]["body"].startswith(f"@[user:{DEVINA}]"), b)
tambah(DEVINA, "k2", "pemilik toko ya", parent=b["komentar_notion"])
komentar.poll(pm, "rina")
q = rina.get_question(b["question_id"])
cek("balasan owner di thread → jawaban Q tersimpan otomatis", q["status"] == "answered" and "pemilik toko" in q["answer"], q)

# 6. Checkpoint & listener
cp = pm.db.execute("SELECT updated_since FROM notion_checkpoint WHERE agent='rina'").fetchone()[0]
cek("checkpoint tersimpan setelah semua halaman", cp.endswith("Z") and cp > "2026")
import listener  # noqa: E402
bangun = []
tambah(DEVINA, "k2", "satu lagi, judulnya pakai huruf kapital di awal saja")
hasil = listener.poll_komentar(pm, {"NOTION_RINA_TOKEN": "x", "NOTION_BUDI_TOKEN": "x"}, wake=lambda a, r: bangun.append(a))
cek("listener: polling semua bot & membangunkan yang dapat komentar", bangun == ["rina"], (hasil, bangun))

# 7. Tugas dioper lewat komentar → bot membuat kartu To Do sendiri
c = tambah(FAIZ, "k1", f"@[user:{RINA}] tolong bantu buatkan dashboard dari data ini")
komentar.poll(pm, "rina")
r1 = kantor.buat_tugas(rina, "rina", c["id"], "Dashboard bantuan PR-1389", "Buat dashboard dari data PR-1389")
cek("bukan owner yang minta → PERLU_IZIN_OWNER, kartu belum dibuat", r1["status"] == "PERLU_IZIN_OWNER"
    and not any(x.get("briefing") for x in RECS.values()), r1)
c2 = tambah(DEVINA, "k1", f"@[user:{RINA}] ya boleh, tolong kerjakan dashboardnya")
komentar.poll(pm, "rina")
r2 = kantor.buat_tugas(rina, "rina", c2["id"], "Dashboard bantuan PR-1389", "Buat dashboard dari data PR-1389")
baru = RECS.get(r2.get("record_id"), {})
cek("owner minta → kartu To Do baru milik bot itu, Assigned By owner, brief menyebut kartu asal",
    r2["status"] == "DIBUAT" and baru["fields"]["Handled By"] == [RINA] and baru["fields"]["Assigned By"] == [DEVINA]
    and "PR-1389" in baru["briefing"] and baru["fields"]["Status"] == "To Do", (r2, baru))
cek("kartu asal diberi komentar 'kartu baru sudah dibuat'", r2["task_ref"] in COMMENTS[-1]["body"], COMMENTS[-1:])
r3 = kantor.buat_tugas(rina, "rina", c2["id"], "Dashboard bantuan PR-1389", "Buat dashboard dari data PR-1389")
cek("dipanggil ulang tidak membuat kartu dobel", r3["record_id"] == r2["record_id"]
    and sum(1 for x in RECS.values() if x.get("briefing")) == 1)

# 8. Komentar yang belum dibalas → bot dibangunkan ulang (maks tiap 5 menit)
pm.db.execute("UPDATE notion_komentar SET status='baru', created_at='2000-01-01T00:00:00.000Z' WHERE agent='budi' AND rowid=(SELECT max(rowid) FROM notion_komentar WHERE agent='budi')")
pm.db.commit()
bangun = []
listener.poll_komentar(pm, {"NOTION_RINA_TOKEN": "x", "NOTION_BUDI_TOKEN": "x"}, wake=lambda a, r: bangun.append((a, r)))
listener.poll_komentar(pm, {"NOTION_RINA_TOKEN": "x", "NOTION_BUDI_TOKEN": "x"}, wake=lambda a, r: bangun.append((a, r)))
cek("komentar belum dibalas → dibangunkan ulang sekali per 5 menit", [a for a, r in bangun if "belum dibalas" in r] == ["budi"], bangun)

srv.shutdown()
print(f"\n{lulus} lulus, {gagal} gagal")
sys.exit(1 if gagal else 0)
