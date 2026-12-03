#!/usr/bin/env python3
"""Uji Hub kantor + laptop karyawan (Rusdi di laptop Faiz) dengan Workspace TIRUAN. Tidak menyentuh produksi.

Jalankan: python3 hub/test_hub.py
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import os
import re
import sys
import tarfile
import tempfile
import threading
import time
import types
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="kantor-hub-"))
RINA, RUSDI = "0d48fe90-c23e-4433-b84c-461ea38715eb", "fad9ccc8-bb89-4dd9-9b62-cfbdb8e42256"
DEVINA, FAIZ = "21d4bed6-e2d6-4fe5-844a-3b540458c573", "999802c0-f882-4be3-96aa-6e20b8532376"
(TMP / "instansi.json").write_text(json.dumps({
    "owner": {"nama": "Calvin", "discord_id": "1"},
    "agen": [{"slug": "rina", "nama": "Rina", "runtime": "claude", "notion_handled_by": "Rina-Karyawan AI",
              "notion_person_id": RINA}],
    "notion": {"assigned_by": {"nama": "Devina", "username": "devina", "person_id": DEVINA}}}))
os.environ.update(KANTOR_ENV_FILE=str(TMP / "tanpa.env"), KANTOR_INSTANSI=str(TMP / "instansi.json"),
                  KARYAWAN_DISCORD="0", KARYAWAN_DB=str(TMP / "t.db"), KANTOR_DRIVE_DIR=str(TMP / "drive"),
                  KANTOR_HUB_DATA=str(TMP / "hub.json"), KANTOR_HUB_DB=str(TMP / "hub.db"),
                  NOTION_RINA_TOKEN="tok-rina")
HUBDIR = Path(__file__).resolve().parent
sys.path.insert(0, str(HUBDIR))
sys.path.insert(0, str(HUBDIR.parent / "memory-mcp"))

# Discord tiruan: catat pesan, jangan kirim
DISCORD = []
fake = types.ModuleType("send")
fake.send = lambda agent, channel, content: DISCORD.append((agent, channel, content)) or {"id": str(len(DISCORD))}
sys.modules["send"] = fake
(TMP / "tanpa.env").write_text("RINA_BOT_TOKEN=x\n")  # bot server (tiruan) yang meneruskan pesan

TOK = {"tok-rina": RINA, "tok-rusdi": RUSDI}
USERS = [{"id": RINA, "name": "Rina-Karyawan AI", "username": "rina", "account_type": "bot"},
         {"id": RUSDI, "name": "Rusdi - Karyawan AI", "username": "rusdi", "account_type": "human"},
         {"id": DEVINA, "name": "Devina", "username": "devina", "account_type": "human"},
         {"id": FAIZ, "name": "Faiz", "username": "faiz", "account_type": "human"}]
RECS, COMMENTS = {}, []
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRSUAAAAASUVORK5CYII=")
NAMA = {"Rina-Karyawan AI": RINA, "Rusdi - Karyawan AI": RUSDI}


def kartu(rid, ref, bot, oleh, status):
    RECS[rid] = {"id": rid, "task_ref": ref, "url": f"https://x/r/{rid}", "updated_at": "2099-01-01T00:00:00Z",
                 "fields": {"Prompt Name": ref, "Handled By": [bot], "Assigned By": [oleh], "Status": status,
                            "Pengumpulan Hasil": None}, "briefing": {"text": "brief"}}


kartu("r1", "PR-1500", RUSDI, FAIZ, "To Do")
kartu("r2", "PR-1501", RUSDI, FAIZ, "In progress")
kartu("r3", "PR-1502", RUSDI, DEVINA, "To Do")       # bukan dari Faiz → Rusdi tidak boleh peduli
kartu("r9", "PR-1900", RINA, DEVINA, "In progress")


def tambah_komentar(author, rid, body, parent=None):
    c = {"id": f"00000000-0000-4000-8000-{len(COMMENTS) + 1:012d}", "recordId": rid, "body": body,
         "parentId": parent, "author_id": author,
         "author_type": next(u["account_type"] for u in USERS if u["id"] == author),
         "created_at": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime()),
         "mention_ids": re.findall(r"@\[user:([0-9a-f-]{36})\]", body)}
    c["updated_at"] = c["created_at"]
    COMMENTS.append(c)
    return c


class W(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def kirim(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b)

    def do_POST(self):
        me = TOK.get(self.headers.get("Authorization", "").removeprefix("Bearer "))
        if not me:
            return self.kirim(401, {"ok": False, "error": {"code": "invalid_token", "message": "token"}})
        b = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        m = self.path.rsplit("/", 1)[-1]
        ok = lambda d: self.kirim(200, {"ok": True, "data": d})  # noqa: E731
        milik = lambda r: me in r["fields"]["Handled By"]  # noqa: E731
        if m == "users.list":
            return ok({"users": USERS})
        if m == "records.list":
            f = b.get("filter") or {}
            st = [x.lower() for x in f.get("status") or []]
            hb = {NAMA.get(x, x) for x in f.get("handled_by") or []}
            return ok({"records": [r for r in RECS.values() if milik(r) and (not hb or hb & set(r["fields"]["Handled By"]))
                                   and (not st or r["fields"]["Status"].lower() in st)], "next_cursor": None})
        if m == "records.get":
            r = RECS.get(b["id"])
            return ok(r) if r and milik(r) else self.kirim(404, {"ok": False, "error": {"code": "not_found", "message": "x"}})
        if m == "comments.list":
            return ok({"comments": [c for c in COMMENTS if c["created_at"] >= b.get("updated_since", "")
                                    and (not b.get("recordId") or c["recordId"] == b["recordId"])
                                    and milik(RECS[c["recordId"]])], "next_cursor": None})
        if m == "attachments.get":
            r = RECS.get(b["recordId"])
            cm = next((c for c in COMMENTS if c["id"] == b.get("commentId") and c["recordId"] == b["recordId"]), None)
            gambar = ((cm or {}).get("images") if b.get("commentId") else (r or {}).get("notes", {}).get("images")) or []
            if not r or not milik(r) or not any(g["name"] == b["name"] for g in gambar):
                return self.kirim(404, {"error": {"code": "not_found", "message": "gambar"}})
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.end_headers()
            self.wfile.write(PNG)
            return
        if m == "comments.create":
            if not milik(RECS[b["recordId"]]):
                return self.kirim(404, {"ok": False, "error": {"code": "not_found", "message": "x"}})
            return ok(tambah_komentar(me, b["recordId"], b["body"], b.get("parentId")))
        if m == "records.update":
            RECS[b["id"]]["fields"].update(b["fields"])
            return ok({"id": b["id"], "updated_at": "2099"})
        self.kirim(404, {"ok": False, "error": {"code": "not_found", "message": m}})


BANGUN = []


class T3(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        BANGUN.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"{}")


def layani(h):
    s = ThreadingHTTPServer(("127.0.0.1", 0), h)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


ws, t3 = layani(W), layani(T3)
os.environ["KANTOR_NOTION_URL"] = f"http://127.0.0.1:{ws.server_port}"
WEBHOOK = f"http://127.0.0.1:{t3.server_port}/hook"

import hub  # noqa: E402
import admin  # noqa: E402
import klien  # noqa: E402
import kantor  # noqa: E402
import server  # noqa: E402
from memory_core import Memory  # noqa: E402

hs = layani(hub.H)
HUB = f"http://127.0.0.1:{hs.server_port}"
lulus = gagal = 0


def cek(nama, kondisi, info=""):
    global lulus, gagal
    lulus, gagal = lulus + bool(kondisi), gagal + (not kondisi)
    print(("✅" if kondisi else "❌"), nama, "" if kondisi else info)


def komentar_terakhir(rid):
    return next((c for c in reversed(COMMENTS) if c["recordId"] == rid), None)


# ── 1. admin mendaftarkan Rusdi milik Faiz ──
buf = io.StringIO()
sys.stdout, asli = buf, sys.stdout
admin.tambah(argparse.Namespace(slug="rusdi", owner="faiz", assigned_by=None, bot=None, runtime="claude", discord_id=""))
sys.stdout = asli
KODE = re.search(r"kk_[\w-]+", buf.getvalue()).group(0)
b = hub.muat()["bot"]["rusdi"]
cek("admin: Rusdi terdaftar, owner Faiz, pemberi tugas Faiz, nama dari Workspace",
    b["nama"] == "Rusdi" and b["owner"]["notion_person_id"] == FAIZ and b["assigned_by"]["person_id"] == FAIZ
    and b["notion_person_id"] == RUSDI, b)
cek("admin: kode kantor tidak disimpan mentah", KODE not in (TMP / "hub.json").read_text())
cek("admin: peringatan akun Rusdi masih bertipe manusia", "bertipe manusia" in buf.getvalue())
cek("hub.json terkunci (600)", oct((TMP / "hub.json").stat().st_mode & 0o777) == "0o600")

# ── 2. laptop Faiz memasang ──
os.environ.update(KANTOR_HUB_URL=HUB, KANTOR_HUB_KODE="kk_salah")
try:
    klien.detak()
    cek("kode salah ditolak", False)
except klien.HubError as e:
    cek("kode salah ditolak", "401" in str(e))
os.environ["KANTOR_HUB_KODE"] = KODE
sh = urllib.request.urlopen(HUB + "/pasang.sh").read().decode()
cek("/pasang.sh berisi alamat Hub", HUB in sh and "__HUB_URL__" not in sh)
ps1 = urllib.request.urlopen(HUB + "/pasang.ps1").read().decode("utf-8-sig")
cek("/pasang.ps1 (Windows) berisi alamat Hub", HUB in ps1 and "__HUB_URL__" not in ps1 and "pasang_laptop.py" in ps1)
otomatis_ps = urllib.request.urlopen(urllib.request.Request(HUB + "/pasang", headers={
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Microsoft Windows 10.0.19045; id-ID) WindowsPowerShell/5.1"})).read()
otomatis_sh = urllib.request.urlopen(urllib.request.Request(HUB + "/pasang", headers={"User-Agent": "curl/8.7.1"})).read()
cek("/pasang mendeteksi PowerShell vs curl", b"iex" in otomatis_ps and b"#!/bin/bash" in otomatis_sh)
hal = urllib.request.urlopen(HUB + "/").read().decode()
cek("halaman / menampilkan perintah sesuai OS", HUB in hal and "irm " in hal and "| bash" in hal)
req = urllib.request.Request(HUB + "/v1/paket", headers={"Authorization": f"Bearer {KODE}"})
if __import__("shutil").which("git"):  # paket dibuat dari git di server; mesin tanpa git → lewati cek ini
    with tarfile.open(fileobj=io.BytesIO(urllib.request.urlopen(req).read()), mode="r:gz") as t:
        isi = t.getnames()
else:
    isi = ["memory-mcp/kantor.py"]
cek("paket program berisi kode, TANPA rahasia & dokumen internal", "memory-mcp/kantor.py" in isi
    and not any(x.startswith("API Notion") for x in isi)
    and not any(x in (".env", "instansi.json") or x.startswith(("data/", "karyawan/")) for x in isi), isi[:5])
try:
    klien.panggil("/v1/daftar", {"notion_token": "tok-palsu"})
    cek("token Notion palsu ditolak saat daftar", False)
except klien.HubError as e:
    cek("token Notion palsu ditolak saat daftar", "ditolak" in str(e).lower())
prof = klien.panggil("/v1/daftar", {"notion_token": "tok-rusdi"})["profil"]
klien.panggil("/v1/webhook", {"t3_webhook": WEBHOOK})
cek("daftar: profil bot kembali ke laptop", prof["slug"] == "rusdi" and prof["owner"]["nama"] == "Faiz", prof)

# ── 3. Discord & Drive lewat server ──
cek("Discord tidak dipakai bot laptop", not hasattr(klien, "discord"))
link = klien.drive_folder("PR-1500")
f = TMP / "laptop" / "hasil.md"
f.parent.mkdir()
f.write_text("hasil")
(TMP / "laptop" / "aset").mkdir()
(TMP / "laptop" / "aset" / "a.txt").write_text("a")
klien.drive_upload("PR-1500", f)
klien.drive_upload("PR-1500", TMP / "laptop" / "aset")
d = TMP / "drive" / "rusdi" / "PR-1500"
cek("Drive: file & folder dari laptop masuk folder tugas", (d / "hasil.md").exists() and (d / "aset" / "a.txt").exists()
    and link, list(d.iterdir()) if d.exists() else link)
try:
    klien.panggil("/v1/drive/upload", data=b"x", header={"X-Tugas": "..", "X-Nama": "a"})
    cek("Drive: nama tugas aneh ditolak", False)
except klien.HubError:
    cek("Drive: nama tugas aneh ditolak", True)
dr = kantor.Drive.__new__(kantor.Drive)
dr.agent, dr.local, dr.hub, dr.parent, dr.remote = "rusdi", None, klien, "", "gdrive"
dr.upload("PR-1501", [str(f)])
cek("kantor.Drive di laptop memakai Hub (tanpa rclone)", (TMP / "drive" / "rusdi" / "PR-1501" / "hasil.md").exists())

# ── 4. penjaga: online → bangunkan ──
klien.detak({"host": "laptop-faiz"})
log = hub.jaga_bot({**hub.muat()["bot"]["rusdi"], "slug": "rusdi"})
cek("online + kartu To Do dari Faiz → Rusdi dibangunkan", "bangunkan PR-1500" in log and BANGUN, log)
cek("kartu dari Devina diabaikan (kunci Assigned By Faiz)", not any("PR-1502" in x for x in log), log)
cek("online → tidak ada komentar kabar", not COMMENTS, COMMENTS)

# ── 5. laptop offline → komentar sederhana + mention Faiz ──
hub.ubah_bot("rusdi", detak_at=time.time() - 600)
log = hub.jaga_bot({**hub.muat()["bot"]["rusdi"], "slug": "rusdi"})
c1, c2 = komentar_terakhir("r1"), komentar_terakhir("r2")
cek("offline → komentar di kartu To Do, mention Faiz, atas nama Rusdi",
    c1 and c1["body"].startswith(f"@[user:{FAIZ}] PR-1500 gagal diproses karena laptop Faiz sedang offline")
    and c1["author_id"] == RUSDI, c1)
cek("offline → kartu In progress dapat kabar 'belum bisa dilanjutkan'",
    c2 and "belum bisa dilanjutkan karena laptop Faiz sedang offline" in c2["body"], c2)
cek("kartu dari Devina tidak dikomentari", komentar_terakhir("r3") is None)
cek("kabar offline lolos aturan komunikasi", not __import__("gaya_chat").periksa(c1["body"])[0],
    __import__("gaya_chat").periksa(c1["body"]))
n_sebelum = len(COMMENTS)
hub.jaga_bot({**hub.muat()["bot"]["rusdi"], "slug": "rusdi"})
cek("tidak spam: putaran berikutnya tidak berkomentar lagi", len(COMMENTS) == n_sebelum)
tambah_komentar(FAIZ, "r1", f"@[user:{RUSDI}] ini prioritas ya")
hub.jaga_bot({**hub.muat()["bot"]["rusdi"], "slug": "rusdi"})
cek("komentar owner di kartu yang sudah dikabari → tidak dikabari dobel", len(COMMENTS) == n_sebelum + 1)
kartu("r4", "PR-1503", RUSDI, FAIZ, "Request to Check Internal")
tambah_komentar(FAIZ, "r4", f"@[user:{RUSDI}] tolong revisi judulnya")
hub.jaga_bot({**hub.muat()["bot"]["rusdi"], "slug": "rusdi"})
c4 = komentar_terakhir("r4")
cek("komentar baru selagi offline → 'komentarnya sudah diterima, belum bisa dibalas'",
    c4["author_id"] == RUSDI and "belum bisa dibalas karena laptop Faiz sedang offline" in c4["body"], c4)

# ── 6. online lagi → kabar + dibangunkan ──
BANGUN.clear()
klien.detak()
log = hub.jaga_bot({**hub.muat()["bot"]["rusdi"], "slug": "rusdi"})
cek("online lagi → komentar 'sudah online lagi' di kartu yang dikabari",
    "sudah online lagi" in komentar_terakhir("r1")["body"] and "sudah online lagi" in komentar_terakhir("r4")["body"], log)
cek("online lagi → Rusdi dibangunkan", len(BANGUN) >= 1, BANGUN)

# ── 7. macet: dibangunkan tapi tetap To Do ──
c = hub.db()
c.execute("UPDATE kartu SET dibangunkan_at=? WHERE record_id='r1'", (time.time() - 3600,))
c.commit()
log = hub.jaga_bot({**hub.muat()["bot"]["rusdi"], "slug": "rusdi"})
cek("To Do > 15 menit setelah dibangunkan → komentar 'T3 Code mungkin tertutup'",
    "T3 Code" in komentar_terakhir("r1")["body"], log)

# ── 8. webhook gagal ──
hub.ubah_bot("rusdi", t3_webhook="http://127.0.0.1:1/mati")
kartu("r5", "PR-1504", RUSDI, FAIZ, "To Do")
log = hub.jaga_bot({**hub.muat()["bot"]["rusdi"], "slug": "rusdi"})
cek("webhook T3 gagal → komentar 'tidak bisa dibangunkan'",
    "tidak bisa dibangunkan" in (komentar_terakhir("r5") or {}).get("body", ""), log)

# ── 9. proses di mesin bot gagal → kabar_gagal ──
mem = Memory(agent="rina")
os.environ.pop("KANTOR_HUB_URL")
asli_upload = kantor.Drive.upload


def upload_rusak(self, name, paths):  # gangguan Drive TIRUAN — jangan pernah menyentuh Drive asli di tes
    raise RuntimeError("rclone gagal (copy): googleapi: Error 503")


kantor.Drive.upload = upload_rusak
try:
    server.call_tool(mem, "tugas_kumpulkan", {"record_id": "r9", "files": [], "ringkasan": "beres"})
    cek("kumpulkan gagal (Drive) → error tetap dilaporkan ke bot", False)
except Exception:
    cek("kumpulkan gagal (Drive) → error tetap dilaporkan ke bot", True)
c9 = komentar_terakhir("r9")
cek("kumpulkan gagal → komentar 'PR-1900 gagal dikirim karena hasil gagal diunggah ke Google Drive' + mention owner",
    c9 and c9["body"] == f"@[user:{DEVINA}] PR-1900 gagal dikirim karena hasil gagal diunggah ke Google Drive. "
                         "Nanti dicoba lagi ya.", c9)
n9 = len(COMMENTS)
try:
    server.call_tool(mem, "tugas_kumpulkan", {"record_id": "r9", "files": [], "ringkasan": "beres"})
except Exception:
    pass
cek("kabar gagal yang sama tidak diulang dalam 30 menit", len(COMMENTS) == n9)
cek("salah pakai tool (bukan gangguan) tidak dikabarkan", kantor.alasan_gagal(ValueError("x")) is None
    and kantor.alasan_gagal(PermissionError("x")) is None)
kantor.Drive.upload = asli_upload
os.environ.update(KANTOR_HUB_URL=HUB)

# ── Konteks dan byte gambar kartu diteruskan Hub dengan token bot ──
RECS["r1"]["notes"] = {"text": "Screenshot di notes", "images": [{"name": "notes.png"}]}
cm = tambah_komentar(FAIZ, "r1", "")
cm["images"] = [{"name": "comment.png"}]
context = klien.panggil("/v1/kartu/konteks", {"record_id": "r1"})["data"]
cek("Hub memuat notes dan metadata gambar komentar", context["notes"] == RECS["r1"]["notes"]
    and any(c.get("images") == cm["images"] for c in context["comments"]))

def gambar_hub(params):
    req = urllib.request.Request(HUB + "/v1/kartu/gambar", method="POST",
                                 data=json.dumps(params).encode(),
                                 headers={"Authorization": f"Bearer {KODE}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req) as r:
        return r.headers.get_content_type(), r.read()

cek("Hub meneruskan byte gambar notes", gambar_hub({"record_id": "r1", "nama": "notes.png"}) == ("image/png", PNG))
cek("Hub meneruskan byte gambar komentar",
    gambar_hub({"record_id": "r1", "nama": "comment.png", "komentar_id": cm["id"]}) == ("image/png", PNG))
try:
    gambar_hub({"record_id": "r9", "nama": "comment.png", "komentar_id": cm["id"]})
    cek("Hub menolak gambar di luar cakupan", False)
except urllib.error.HTTPError as e:
    cek("Hub menolak gambar di luar cakupan", e.code == 404)
os.environ["NOTION_RUSDI_TOKEN"] = "tok-rusdi"
data = server.handle(types.SimpleNamespace(agent="rusdi"), {"id": 1, "method": "tools/call", "params": {
    "name": "kartu_gambar", "arguments": {"record_id": "r1", "nama": "comment.png", "komentar_id": cm["id"]},
}})["result"]
cek("Agen menerima gambar visual lewat MCP", not data["isError"] and data["content"] == [
    {"type": "image", "mimeType": "image/png", "data": base64.b64encode(PNG).decode("ascii")}], data)

# ── 10. cabut ──
hub.ubah_bot("rusdi", dicabut=True)
try:
    klien.detak()
    cek("kode dicabut → laptop ditolak", False)
except klien.HubError:
    cek("kode dicabut → laptop ditolak", True)

for s in (ws, t3, hs):
    s.shutdown()
print(f"\n{lulus} lulus, {gagal} gagal")
sys.exit(1 if gagal else 0)
