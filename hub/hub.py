#!/usr/bin/env python3
"""Hub kantor (jalan di SERVER, tanpa Discord: bot laptop bicara lewat komentar Notion): pintu untuk bot yang bekerja di laptop karyawan (mis. Rusdi di laptop Faiz).

Laptop karyawan hanya memegang T3 + akun AI-nya + token Notion bot-nya. Lewat Hub (dengan "kode kantor") ia:
  • menaruh hasil kerja di Drive     POST /v1/drive/folder   {nama} · POST /v1/drive/upload (isi file mentah)
  • melapor masih hidup (tiap menit) POST /v1/detak
  • mendaftar saat dipasang          POST /v1/daftar         {notion_token, t3_webhook}
  • membaca notes dan komentar      POST /v1/kartu/konteks {record_id}
  • membaca gambar kartu           POST /v1/kartu/gambar  {record_id, nama, komentar_id?}
  • mengambil paket program          GET  /v1/paket          (git archive HEAD: kode, skill, aturan; TANPA rahasia)
Tanpa auth:                          GET  /pasang.sh (Mac/Linux), GET /pasang.ps1 (Windows), GET /sehat

PENJAGA (tiap 60 detik, per bot remote, memakai token Notion bot itu):
  • kartu To Do / Revision baru → bangunkan bot lewat webhook T3 laptop
  • laptop OFFLINE (tidak ada detak > 5 menit) padahal ada kartu To Do / In progress / Revision, atau ada komentar
    baru untuk bot → bot berkomentar di kartu, me-mention ownernya, dengan bahasa sederhana. Sekali per kartu per
    kejadian offline. Begitu online lagi → komentar singkat "sudah online, lanjut" + bot dibangunkan.
  • dibangunkan tapi 15 menit kartu tetap To Do → komentar "belum mulai, T3 di laptop mungkin tertutup".
  • webhook T3 gagal dipanggil → komentar "gagal dibangunkan".

Rahasia ada di data/hub.json (chmod 600, tidak pernah di-commit). Kelola bot remote: python3 hub/admin.py
Jalankan: python3 hub/hub.py   (layanan: systemctl --user status kantor-hub)
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import traceback
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(os.environ.get("KANTOR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "memory-mcp"))
import kantor  # noqa: E402

DATA = Path(os.environ.get("KANTOR_HUB_DATA") or ROOT / "data" / "hub.json")
DB = Path(os.environ.get("KANTOR_HUB_DB") or ROOT / "data" / "hub.db")
PORT = int(os.environ.get("KANTOR_HUB_PORT") or 8790)
OFFLINE_MENIT = float(os.environ.get("KANTOR_HUB_OFFLINE_MENIT") or 5)
MACET_MENIT = float(os.environ.get("KANTOR_HUB_MACET_MENIT") or 15)
JEDA = float(os.environ.get("KANTOR_HUB_JEDA") or 60)
KUNCI = threading.Lock()


def log(*a) -> None:
    print(time.strftime("[%Y-%m-%d %H:%M:%S]"), *a, flush=True)


# ───────────────────────── data bot remote ─────────────────────────
def muat() -> dict:
    try:
        return json.loads(DATA.read_text())
    except FileNotFoundError:
        return {"bot": {}}


def simpan(d: dict) -> None:
    DATA.parent.mkdir(parents=True, exist_ok=True)
    tmp = DATA.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1))
    os.chmod(tmp, 0o600)
    os.replace(tmp, DATA)


def sidik(kode: str) -> str:
    return hashlib.sha256(kode.encode()).hexdigest()


def bot_dari_kode(kode: str) -> tuple[str, dict] | None:
    s = sidik(kode)
    for slug, b in muat()["bot"].items():
        if b.get("kode_sha256") == s and not b.get("dicabut"):
            return slug, b
    return None


def ubah_bot(slug: str, **kv) -> dict:
    with KUNCI:
        d = muat()
        d["bot"][slug].update(kv)
        simpan(d)
        return d["bot"][slug]


def db() -> sqlite3.Connection:
    c = sqlite3.connect(DB, timeout=30)
    c.row_factory = sqlite3.Row
    c.executescript("""
    CREATE TABLE IF NOT EXISTS kartu (slug TEXT, record_id TEXT, task_ref TEXT, status TEXT,
        dibangunkan_at REAL, kabar_offline_at REAL, kabar_macet_at REAL, kabar_gagal_at REAL,
        PRIMARY KEY (slug, record_id));
    CREATE TABLE IF NOT EXISTS kondisi (slug TEXT PRIMARY KEY, online INTEGER, berubah_at REAL,
        komentar_sejak TEXT);
    CREATE TABLE IF NOT EXISTS komentar_lihat (slug TEXT, id TEXT, PRIMARY KEY (slug, id));
    """)
    return c


# ───────────────────────── Notion & Drive atas nama bot remote ─────────────────────────
def notion(b: dict) -> "kantor.Notion":
    n = kantor.Notion.__new__(kantor.Notion)
    e = kantor.env()
    n.agent, n.token = b["slug"], b["notion_token"]
    n.base = (e.get("KANTOR_NOTION_URL") or kantor.CFG["notion"]["base_url"]).rstrip("/")
    n.db, n.k, n.st = kantor.CFG["notion"]["database"], kantor.CFG["notion"]["kolom"], kantor.CFG["notion"]["status"]
    n.me = {"handled_by": b["notion_handled_by"], "person_id": b["notion_person_id"]}
    n.assigned_by, n._users = b.get("assigned_by"), None
    n.pemberi = [x for x in [n.assigned_by, *(b.get("assigned_by_tambahan") or [])] if x]
    return n


def drive(b: dict) -> "kantor.Drive":
    d = kantor.Drive.__new__(kantor.Drive)
    d.agent, d.remote, d.hub = b["slug"], kantor.CFG["drive"]["rclone_remote"], None
    d.local = kantor.env().get("KANTOR_DRIVE_DIR")
    d.parent = b.get("drive_folder") or ""
    if not d.parent and not d.local:  # folder induk bot dibuat otomatis: "Kantor AI - <Nama>" di root Drive
        nama = f"Kantor AI - {b['nama']}"
        subprocess.run(["rclone", "mkdir", f"{d.remote}:{nama}"], capture_output=True, timeout=120)
        r = subprocess.run(["rclone", "lsjson", f"{d.remote}:", "--dirs-only"], capture_output=True, text=True,
                           timeout=120)
        fid = next((x["ID"] for x in json.loads(r.stdout or "[]") if x.get("Name") == nama), "")
        if not fid:
            raise RuntimeError(f"Folder Drive '{nama}' gagal dibuat: {r.stderr[-300:]}")
        d.parent = fid
        ubah_bot(b["slug"], drive_folder=fid)
    return d


def bangunkan(b: dict, alasan: str) -> bool:
    url = b.get("t3_webhook")
    if not url:
        return False
    try:
        req = urllib.request.Request(url, method="POST", headers={"Content-Type": "application/json", "User-Agent": "kantor-ai/1"},
                                     data=json.dumps({"agent": b["slug"], "alasan": alasan}).encode())
        urllib.request.urlopen(req, timeout=20).read()
        return True
    except Exception as e:
        log("⚠️  webhook", b["slug"], repr(e)[:200])
        return False


# ───────────────────────── kabar ke owner lewat komentar kartu ─────────────────────────
def kabar(b: dict, n: "kantor.Notion", record_id: str, isi: str) -> bool:
    oid = (b.get("owner") or {}).get("notion_person_id") or n.owner_id()
    try:
        n.komentar(record_id, (f"@[user:{oid}] " if oid else "") + isi)
        return True
    except Exception as e:
        log("⚠️  komentar", b["slug"], record_id[:8], repr(e)[:200])
        return False


def teks_offline(b, ref, status):
    o = (b.get("owner") or {}).get("nama", "owner")
    if status == "jalan":
        return (f"{ref} belum bisa dilanjutkan karena laptop {o} sedang offline atau tidak tersambung internet. "
                f"Kartunya aman, nanti {b['nama']} lanjutkan otomatis begitu laptop online lagi.")
    return (f"{ref} gagal diproses karena laptop {o} sedang offline atau tidak tersambung internet. "
            f"Kartunya aman, nanti {b['nama']} kerjakan otomatis begitu laptop online lagi.")


def online(b: dict) -> bool:
    return time.time() - float(b.get("detak_at") or 0) < OFFLINE_MENIT * 60


def jaga_bot(b: dict) -> list[str]:
    """Satu putaran penjaga untuk satu bot remote. Return catatan kejadian (untuk log/tes)."""
    out = []
    if not b.get("notion_token") or b.get("dicabut"):
        return out
    n, c, sekarang = notion(b), db(), time.time()
    on = online(b)
    k = c.execute("SELECT * FROM kondisi WHERE slug=?", (b["slug"],)).fetchone()
    kembali = bool(k) and not k["online"] and on
    if not k or bool(k["online"]) != on:
        c.execute("INSERT OR REPLACE INTO kondisi(slug, online, berubah_at, komentar_sejak) VALUES (?,?,?,?)",
                  (b["slug"], int(on), sekarang, k["komentar_sejak"] if k else None))
        out.append(f"{b['slug']} {'ONLINE' if on else 'OFFLINE'}")
    owner_nama = (b.get("owner") or {}).get("nama", "owner")
    if kembali:  # laptop online lagi → tutup kabar offline di semua kartu yang sempat dikabari
        for row in c.execute("SELECT * FROM kartu WHERE slug=? AND kabar_offline_at IS NOT NULL", (b["slug"],)).fetchall():
            ref = row["task_ref"] or "kartu ini"
            if kabar(b, n, row["record_id"], f"laptop {owner_nama} sudah online lagi, {b['nama']} lanjut "
                                             f"mengerjakan {ref} ya." if row["status"] != "komentar" else
                     f"laptop {owner_nama} sudah online lagi, {b['nama']} segera balas komentarnya ya."):
                out.append(f"kabar online {ref}")
        c.execute("UPDATE kartu SET kabar_offline_at=NULL, dibangunkan_at=NULL WHERE slug=?", (b["slug"],))
        c.execute("DELETE FROM kartu WHERE slug=? AND status='komentar'", (b["slug"],))
    st = n.st
    kartu = n.list([st["todo"], st["jalan"], st["revisi"]])
    aktif = {r["id"] for r in kartu}
    for r in kartu:
        ref = r.get("task_ref") or r["id"][:8]
        status = next(x for x in ("todo", "jalan", "revisi") if n.is_status(r, x))
        row = c.execute("SELECT * FROM kartu WHERE slug=? AND record_id=?", (b["slug"], r["id"])).fetchone()
        if not row:
            c.execute("INSERT INTO kartu(slug, record_id, task_ref, status) VALUES (?,?,?,?)",
                      (b["slug"], r["id"], ref, status))
            row = c.execute("SELECT * FROM kartu WHERE slug=? AND record_id=?", (b["slug"], r["id"])).fetchone()
        elif row["status"] != status:  # status berubah → hitung ulang pengingat macet
            c.execute("UPDATE kartu SET status=?, kabar_macet_at=NULL, dibangunkan_at=NULL WHERE slug=? AND "
                      "record_id=?", (status, b["slug"], r["id"]))
            row = c.execute("SELECT * FROM kartu WHERE slug=? AND record_id=?", (b["slug"], r["id"])).fetchone()
        if not on:
            if not row["kabar_offline_at"] and kabar(b, n, r["id"], teks_offline(b, ref, status)):
                c.execute("UPDATE kartu SET kabar_offline_at=? WHERE slug=? AND record_id=?", (sekarang, b["slug"], r["id"]))
                out.append(f"kabar offline {ref}")
            continue
        if status in ("todo", "revisi"):
            if not row["dibangunkan_at"]:
                if bangunkan(b, f"kartu {ref} menunggu"):
                    c.execute("UPDATE kartu SET dibangunkan_at=? WHERE slug=? AND record_id=?", (sekarang, b["slug"], r["id"]))
                    out.append(f"bangunkan {ref}")
                elif not row["kabar_gagal_at"] and kabar(
                        b, n, r["id"], f"{ref} gagal diproses karena {b['nama']} tidak bisa dibangunkan di laptop "
                                       f"{(b.get('owner') or {}).get('nama', 'owner')}. Coba buka T3 Code di laptop, "
                                       f"nanti otomatis dicoba lagi."):
                    c.execute("UPDATE kartu SET kabar_gagal_at=? WHERE slug=? AND record_id=?", (sekarang, b["slug"], r["id"]))
                    out.append(f"kabar gagal bangun {ref}")
            elif (sekarang - row["dibangunkan_at"] > MACET_MENIT * 60 and not row["kabar_macet_at"]
                  and kabar(b, n, r["id"], f"{ref} belum mulai dikerjakan padahal laptop "
                                           f"{(b.get('owner') or {}).get('nama', 'owner')} online. Kemungkinan T3 Code "
                                           f"di laptop tertutup. Coba dibuka ya, nanti {b['nama']} langsung lanjut.")):
                c.execute("UPDATE kartu SET kabar_macet_at=? WHERE slug=? AND record_id=?", (sekarang, b["slug"], r["id"]))
                out.append(f"kabar macet {ref}")
    # kartu yang sudah keluar dari antrean (Request to Check Internal / Done / Hold) → lupakan
    for row in c.execute("SELECT record_id, status FROM kartu WHERE slug=?", (b["slug"],)).fetchall():
        if row["record_id"] not in aktif and row["status"] != "komentar":
            c.execute("DELETE FROM kartu WHERE slug=? AND record_id=?", (b["slug"], row["record_id"]))
    # komentar untuk bot selagi laptop offline → kabari sekali per kartu
    out += jaga_komentar(b, n, c, on)
    if kembali:
        bangunkan(b, "laptop online lagi")
    c.commit()
    c.close()
    return out


def jaga_komentar(b: dict, n: "kantor.Notion", c: sqlite3.Connection, on: bool) -> list[str]:
    out = []
    k = c.execute("SELECT komentar_sejak FROM kondisi WHERE slug=?", (b["slug"],)).fetchone()
    mulai = datetime.now(timezone.utc)
    sejak = k["komentar_sejak"] if k and k["komentar_sejak"] else (mulai - timedelta(minutes=10)).strftime(
        "%Y-%m-%dT%H:%M:%S.000Z")
    semua = n.komentar_sejak(sejak)
    me = b["notion_person_id"]
    sudah = set()
    for cm in semua:
        if c.execute("SELECT 1 FROM komentar_lihat WHERE slug=? AND id=?", (b["slug"], cm["id"])).fetchone():
            continue
        c.execute("INSERT INTO komentar_lihat VALUES (?,?)", (b["slug"], cm["id"]))
        if on or cm.get("author_id") == me or cm.get("author_type") == "bot" or cm["recordId"] in sudah:
            continue
        row = c.execute("SELECT kabar_offline_at FROM kartu WHERE slug=? AND record_id=?",
                        (b["slug"], cm["recordId"])).fetchone()
        if row and row["kabar_offline_at"]:
            continue  # kartu ini sudah dikabari di kejadian offline yang sama
        if kabar(b, n, cm["recordId"], f"komentarnya sudah diterima, tapi belum bisa dibalas karena laptop "
                                       f"{(b.get('owner') or {}).get('nama', 'owner')} sedang offline atau tidak "
                                       f"tersambung internet. Nanti {b['nama']} balas begitu laptop online lagi."):
            sudah.add(cm["recordId"])
            c.execute("INSERT OR IGNORE INTO kartu(slug, record_id, status) VALUES (?,?,?)",
                      (b["slug"], cm["recordId"], "komentar"))
            c.execute("UPDATE kartu SET kabar_offline_at=? WHERE slug=? AND record_id=?",
                      (time.time(), b["slug"], cm["recordId"]))
            out.append(f"kabar offline komentar {cm['recordId'][:8]}")
    mundur = (mulai - timedelta(minutes=2)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    c.execute("UPDATE kondisi SET komentar_sejak=? WHERE slug=?", (mundur, b["slug"]))
    return out


def penjaga() -> None:
    while True:
        for slug, b in list(muat()["bot"].items()):
            try:
                for x in jaga_bot({**b, "slug": slug}):
                    log("👀", slug, x)
            except Exception as e:  # Workspace/jaringan server bermasalah → coba lagi putaran berikutnya
                log("⚠️  penjaga", slug, repr(e)[:300])
        time.sleep(JEDA)


# ───────────────────────── HTTP ─────────────────────────
def paket() -> bytes:
    """Program untuk laptop: isi commit terakhir repo (tanpa .env, data/, karyawan/ — tidak pernah di-commit)."""
    r = subprocess.run(["git", "-C", str(ROOT), "archive", "--format=tar.gz", "HEAD", "--", ".",
                        ":(exclude)API Notion"], capture_output=True, timeout=120)
    if r.returncode:
        raise RuntimeError(r.stderr.decode()[-300:])
    return r.stdout


class H(BaseHTTPRequestHandler):
    server_version = "kantor-hub/1"

    def log_message(self, fmt, *a):
        pass

    def log_request(self, code="-", size="-"):  # catat jalur + status saja (tanpa header/kode/token)
        ip = self.headers.get("Cf-Connecting-Ip", self.client_address[0]) if self.headers else self.client_address[0]
        log(f"↪ {self.command} {self.path.split('?')[0][:80]} {code} dari {ip}")

    def kirim(self, code: int, obj=None, raw: bytes | None = None, ctype="application/json"):
        b = raw if raw is not None else json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "private, no-store")
        self.end_headers()
        self.wfile.write(b)

    def salah(self, code: int, pesan: str):
        self.kirim(code, {"ok": False, "error": pesan})

    def bot(self):
        kode = self.headers.get("Authorization", "").removeprefix("Bearer ").strip()
        hit = bot_dari_kode(kode) if kode else None
        if not hit:
            self.salah(401, "kode kantor salah atau sudah dicabut")
            return None
        slug, b = hit
        return {**b, "slug": slug}

    def url_publik(self) -> str:
        host = self.headers.get("X-Forwarded-Host") or self.headers.get("Host") or f"127.0.0.1:{PORT}"
        proto = self.headers.get("X-Forwarded-Proto") or ("https" if self.headers.get("Cf-Ray") else "http")
        return muat().get("url_publik") or f"{proto}://{host}"

    def do_GET(self):
        try:
            if self.path == "/sehat":
                return self.kirim(200, {"ok": True})
            if self.path in ("/", "/index.html"):  # halaman: deteksi OS di browser, tampilkan 1 perintah yang cocok
                s = (ROOT / "hub" / "pasang.html").read_text().replace("__HUB_URL__", self.url_publik())
                return self.kirim(200, raw=s.encode(), ctype="text/html; charset=utf-8")
            if self.path.split("?")[0] == "/pasang":  # satu alamat untuk semua: PowerShell → .ps1, selain itu → .sh
                ps = "powershell" in self.headers.get("User-Agent", "").lower()
                self.path = "/pasang.ps1" if ps else "/pasang.sh"
            if self.path.startswith("/pasang.sh"):
                s = (ROOT / "hub" / "pasang-laptop.sh").read_text().replace("__HUB_URL__", self.url_publik())
                return self.kirim(200, raw=s.encode(), ctype="text/x-shellscript; charset=utf-8")
            if self.path.startswith("/pasang.ps1"):  # Windows: irm <hub>/pasang.ps1 | iex
                s = (ROOT / "hub" / "pasang-windows.ps1").read_text().replace("__HUB_URL__", self.url_publik())
                return self.kirim(200, raw=s.encode("utf-8-sig"), ctype="text/plain; charset=utf-8")
            b = self.bot()
            if not b:
                return
            if self.path == "/v1/paket":
                return self.kirim(200, raw=paket(), ctype="application/gzip")
            self.salah(404, "tidak ada")
        except Exception as e:
            log("⚠️  GET", self.path, traceback.format_exc()[-400:])
            self.salah(500, str(e)[:300])

    def do_POST(self):
        try:
            b = self.bot()
            if not b:
                return
            n_len = int(self.headers.get("Content-Length") or 0)
            if n_len > 210 * 1024 * 1024:
                return self.salah(413, "file lebih dari 200 MB")
            raw = self.rfile.read(n_len) if n_len else b""
            p = self.path
            if p == "/v1/drive/upload":
                return self.kirim(200, unggah(b, raw, self.headers))
            body = json.loads(raw or b"{}")
            if p in ("/v1/kartu/konteks", "/v1/kartu/gambar"):
                if not b.get("notion_token"):
                    return self.salah(403, "token Workspace belum terdaftar")
                n = notion(b)
                record_id = body.get("record_id")
                if not isinstance(record_id, str) or not record_id:
                    return self.salah(400, "record_id wajib diisi")
                if p == "/v1/kartu/konteks":
                    return self.kirim(200, {"ok": True, "data": n.konteks_kartu(record_id)})
                nama, komentar_id = body.get("nama"), body.get("komentar_id")
                if not isinstance(nama, str) or not nama or (komentar_id is not None and not isinstance(komentar_id, str)):
                    return self.salah(400, "nama gambar atau komentar_id tidak valid")
                mime, gambar = n.gambar_kartu(record_id, nama, komentar_id)
                return self.kirim(200, raw=gambar, ctype=mime)
            if p == "/v1/detak":
                ubah_bot(b["slug"], detak_at=time.time(), detak_info={k: str(v)[:200] for k, v in body.items()})
                return self.kirim(200, {"ok": True, "bot": b["slug"]})
            if p == "/v1/daftar":
                return self.kirim(200, daftar(b, body))
            if p == "/v1/webhook":
                ubah_bot(b["slug"], t3_webhook=str(body.get("t3_webhook", "")).strip())
                return self.kirim(200, {"ok": True})
            if p == "/v1/drive/folder":
                return self.kirim(200, {"ok": True, "link": drive(b).folder(str(body["nama"])[:100])})
            self.salah(404, "tidak ada")
        except kantor.NotionError as e:
            self.salah(e.status, e.message)
        except Exception as e:
            log("⚠️  POST", self.path, traceback.format_exc()[-400:])
            self.salah(500, str(e)[:300])


def daftar(b: dict, body: dict) -> dict:
    """Dipanggil installer laptop: simpan token Notion bot (untuk kabar offline) + webhook T3, kirim profil bot."""
    tok = str(body.get("notion_token") or "").strip()
    if tok:
        uji = notion({**b, "notion_token": tok})
        try:
            uji.rpc("users.list", {})
        except kantor.NotionError as e:
            raise RuntimeError("Token Notion ditolak: " + ("ini bukan token bot pribadi" if e.status == 403
                                                            else e.message)) from None
        b = {**ubah_bot(b["slug"], notion_token=tok, detak_at=time.time()), "slug": b["slug"]}  # baru dipasang = online
    if body.get("t3_webhook"):
        b = {**ubah_bot(b["slug"], t3_webhook=str(body["t3_webhook"]).strip()), "slug": b["slug"]}
    return {"ok": True, "profil": {k: b.get(k) for k in ("slug", "nama", "runtime", "owner", "assigned_by",
                                                       "notion_handled_by", "notion_person_id")}}


def unggah(b: dict, raw: bytes, h) -> dict:
    tugas = urllib.parse.unquote(h.get("X-Tugas", ""))[:100]
    nama = Path(urllib.parse.unquote(h.get("X-Nama", ""))).name[:200]
    if not tugas or not nama or "/" in tugas or tugas.startswith("."):
        raise ValueError("X-Tugas / X-Nama tidak valid")
    tmp = Path(tempfile.mkdtemp(prefix="hub-"))
    try:
        if h.get("X-Kemas") == "tar":
            with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as t:
                t.extractall(tmp, filter="data")
            src = tmp / nama
        else:
            src = tmp / nama
            src.write_bytes(raw)
        if not src.exists():
            raise ValueError("isi kiriman tidak cocok dengan X-Nama")
        dr = drive(b)
        if dr.local:
            dr.folder(tugas)
        dr.upload(tugas, [str(src)])
        return {"ok": True, "nama": nama}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    threading.Thread(target=penjaga, daemon=True).start()
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), H)
    log(f"🟢 hub menyala di http://127.0.0.1:{PORT} · {len(muat()['bot'])} bot remote")
    srv.serve_forever()


if __name__ == "__main__":
    main()
