"""Tahap 3: antrean tugas Notion (Auto Audit Workspace) + pengumpulan hasil ke Google Drive.

Tanpa dependensi Python luar. Drive memakai `rclone` (open source, remote "gdrive").
Konfigurasi: ../kantor.json (bukan rahasia) + ../.env (token):
    NOTION_<BOT>_TOKEN (mis. NOTION_RINA_TOKEN) → token BOT PRIBADI tiap bot ("Baca dan ubah tugas milik agen").
                                                 Komentar & perubahan status tercatat atas nama bot itu.
    NOTION_N8N_TOKEN                            → token "Baca tugas" (dipakai n8n membaca antrean)
Token bersama lama (NOTION_TOKEN) sudah dicabut dan TIDAK dipakai lagi.
Untuk tes: env KANTOR_NOTION_URL (server tiruan) dan KANTOR_DRIVE_DIR (folder lokal pengganti Drive).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

import instansi

ROOT = Path(__file__).resolve().parent.parent


def hub():
    """Klien Hub kantor (laptop karyawan: Discord & Drive dititipkan ke server). None kalau tidak dipakai."""
    import sys
    sys.path.insert(0, str(ROOT / "hub"))
    import klien
    return klien if klien.aktif() else None
CFG = json.loads((ROOT / "kantor.json").read_text())


def env() -> dict:
    out = {}
    p = Path(os.environ.get("KANTOR_ENV_FILE") or ROOT / ".env")  # tes: arahkan ke file kosong
    if p.exists():
        for line in p.read_text().splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                out[k.strip()] = v.strip()
    out.update({k: v for k, v in os.environ.items() if k.startswith(("NOTION_", "KANTOR_"))})
    return out


class NotionError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(f"{status} {code}: {message}")
        self.status, self.code, self.message = status, code, message


# ───────────────────────── Notion (Auto Audit Workspace) ─────────────────────────
class Notion:
    """Satu token bot pribadi per bot (NOTION_<BOT>_TOKEN). Kode ini tetap memastikan agen hanya menyentuh tugas
    yang Handled By dirinya dan Assigned By pemberi tugas yang dikunci."""

    def __init__(self, agent: str):
        e = env()
        self.agent = agent.lower()
        self.base = (e.get("KANTOR_NOTION_URL") or CFG["notion"]["base_url"]).rstrip("/")
        self.db = CFG["notion"]["database"]
        kunci = f"NOTION_{self.agent.upper().replace('-', '_')}_TOKEN"
        self.token = e.get(kunci)
        if not self.token:
            raise RuntimeError(f"Token bot pribadi Notion belum diisi di .env ({kunci}). Minta CTO menerbitkan "
                               "token bot pribadi untuk bot ini (Pengaturan → Token layanan → Token bot pribadi).")
        self.k = CFG["notion"]["kolom"]
        self.st = CFG["notion"]["status"]
        a = instansi.cari(self.agent) or {}
        legacy = (CFG["notion"].get("agen") or {}).get(self.agent) or {}
        self.me = {"handled_by": a.get("notion_handled_by") or legacy.get("handled_by", ""),
                   "person_id": a.get("notion_person_id") or legacy.get("person_id", "")}
        if not (self.me["handled_by"] or self.me["person_id"]):
            raise RuntimeError(f"Agen '{self.agent}' belum punya identitas Notion (Handled By) di instansi.json.")
        # Kunci per owner: hanya kartu yang "Assigned By" orang ini (kolom person ATAU select lama "(Notion)").
        # Bot boleh punya pemberi tugas sendiri (mis. Rusdi → Faiz); kalau tidak, ikut kunci instalasi.
        self.assigned_by = a.get("assigned_by") or instansi.assigned_by()
        # Pemberi tugas tambahan per bot (mis. Rina: Wahyu & Admin selain Devina). Kartu dari mereka ikut dikerjakan
        # dan komentar mereka diperlakukan setara owner kartu.
        self.pemberi = [x for x in [self.assigned_by, *(a.get("assigned_by_tambahan") or [])] if x]
        self._users = None

    @property
    def pemberi(self) -> list[dict]:
        """Semua pemberi tugas yang diizinkan (utama + tambahan). Objek yang dibuat tanpa __init__ ikut kunci utama."""
        return self.__dict__.get("_pemberi") or [x for x in [getattr(self, "assigned_by", None)] if x]

    @pemberi.setter
    def pemberi(self, v: list[dict]) -> None:
        self._pemberi = v

    def rpc(self, method: str, body: dict, *, gambar=False):
        req = urllib.request.Request(f"{self.base}/api/rpc/{method}", method="POST",
                                     data=json.dumps(body).encode(), headers={
                                         "Authorization": f"Bearer {self.token}",
                                         "Content-Type": "application/json",
                                         "User-Agent": "kantor-ai/0.3"})
        for attempt in range(4):
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    if gambar:
                        mime = r.headers.get_content_type()
                        if mime not in ("image/png", "image/jpeg", "image/gif", "image/webp"):
                            raise NotionError(502, "format_gambar", "Workspace tidak mengirim gambar yang didukung")
                        limit = 30 * 1024 * 1024
                        raw = r.read(limit + 1)
                        if len(raw) > limit:
                            raise NotionError(413, "ukuran_gambar", "Lampiran melebihi 30 MB")
                        return mime, raw
                    return json.loads(r.read())["data"]
            except urllib.error.HTTPError as ex:
                try:
                    err = json.loads(ex.read()).get("error", {})
                except Exception:
                    err = {}
                if ex.code == 429 and attempt < 3:
                    time.sleep(float(ex.headers.get("Retry-After") or 5))
                    continue
                raise NotionError(ex.code, err.get("code", "http_error"), err.get("message", str(ex)))

    def schema(self) -> dict:
        return self.rpc("databases.schema", {"database": self.db})

    def list(self, status: list[str]) -> list[dict]:
        out, cursor = [], None
        while True:
            body = {"database": self.db, "filter": {"status": status, "handled_by": [self.me["handled_by"]]},
                    "limit": 100, "cursor": cursor}
            d = self.rpc("records.list", body)
            out += [r for r in d["records"] if self.mine(r)]
            cursor = d.get("next_cursor")
            if not cursor:
                return out

    def mine(self, rec: dict) -> bool:
        f = rec.get("fields") or {}
        v = f.get(self.k["handled_by"])
        vals = v if isinstance(v, list) else [v]
        if not any(x and x in (self.me["person_id"], self.me["handled_by"]) for x in vals):
            return False
        return self.dari_pemberi_tugas(rec)

    def dari_pemberi_tugas(self, rec: dict) -> bool:
        """True jika kartu ditugaskan oleh orang yang dikunci di instansi.json (atau tanpa kunci)."""
        if not self.pemberi:
            return True
        f = rec.get("fields") or {}
        kunci = {str(x).strip().lower() for ab in self.pemberi
                 for x in (ab.get("person_id"), ab.get("username"), ab.get("nama")) if x}
        for kol in (self.k.get("assigned_by", "Assigned By"), self.k.get("assigned_by_lama", "Assigned By (Notion)")):
            v = f.get(kol)
            for x in (v if isinstance(v, list) else [v]):
                if isinstance(x, dict):
                    x = x.get("id") or x.get("name")
                if x is not None and str(x).strip().lower() in kunci:
                    return True
        return False

    def get(self, rid: str) -> dict:
        rec = self.rpc("records.get", {"id": rid})
        if not self.mine(rec):
            sebab = ("bukan ditugaskan oleh " + " / ".join(x.get("nama", "?") for x in self.pemberi)) \
                if not self.dari_pemberi_tugas(rec) \
                else f"bukan Handled By {self.agent}"
            raise NotionError(403, "bukan_tugasmu", f"Tugas {rec.get('task_ref')} {sebab}")
        return rec

    def update(self, rid: str, fields: dict, bukti: dict | None = None) -> dict:
        """bukti = {"owner_command_comment_id": ...} atau {"owner_command_ref": <permalink Discord>}.
        Done & Hold TIDAK PERNAH otomatis: wajib bukti perintah owner (hanya lewat putuskan())."""
        st = str(fields.get(self.k["status"], "")).strip().lower()
        if st in (self.st["done"].lower(), self.st["tahan"].lower()) and not bukti:
            raise NotionError(403, "khusus_pm", f"Status {fields[self.k['status']]} hanya atas perintah owner: "
                                                "pakai tugas_putuskan dengan pesan_id atau komentar_id owner.")
        body = {"id": rid, "fields": {k: v for k, v in fields.items() if k}}
        body.update({k: v for k, v in (bukti or {}).items() if k in ("owner_command_comment_id", "owner_command_ref") and v})
        return self.rpc("records.update", body)

    def set_status(self, rid: str, key: str, extra: dict | None = None, bukti: dict | None = None) -> str | None:
        """Ubah status; jika API menolak perpindahan, field lain tetap disimpan. Return pesan gagal/None."""
        try:
            self.update(rid, {self.k["status"]: self.st[key], **(extra or {})}, bukti=bukti)
            return None
        except NotionError as e:
            if e.code not in ("invalid_transition", "bad_request", "bot_token_required"):
                raise
            if extra:
                self.update(rid, extra)
            return e.message

    # ── pengguna & komentar ──
    def users(self) -> list[dict]:
        if self._users is None:
            self._users = self.rpc("users.list", {}).get("users") or []
        return self._users

    def cari_user(self, q: str) -> dict | None:
        """Cari pengguna Workspace dari UUID, username, atau nama (Rina → 'Rina-Karyawan AI')."""
        q = str(q or "").strip().lstrip("@").lower()
        if not q:
            return None
        us = self.users()
        for cocok in (lambda u: u["id"].lower() == q, lambda u: (u.get("username") or "").lower() == q,
                      lambda u: (u.get("name") or "").lower() == q,
                      lambda u: (u.get("name") or "").lower().replace(" ", "").startswith(q.replace(" ", ""))):
            hit = [u for u in us if cocok(u)]
            if len(hit) == 1:
                return hit[0]
        return None

    def mention(self, q: str) -> str:
        u = self.cari_user(q)
        if not u:
            raise ValueError(f"Pengguna Workspace '{q}' tidak ditemukan (cek nama/username di users.list).")
        return f"@[user:{u['id']}]"

    def owner_id(self, rec: dict | None = None) -> str | None:
        """UUID owner kartu = pemberi tugas yang tercantum di kartu, lalu Assigned By utama, lalu Assigned By pertama."""
        v = ((rec or {}).get("fields") or {}).get(self.k.get("assigned_by", "Assigned By"))
        v = v if isinstance(v, list) else [v]
        izin = [x.get("person_id") for x in self.pemberi if x.get("person_id")]
        hit = next((x for x in izin if x in v), None)
        if hit:
            return hit
        ab = self.assigned_by or {}
        if ab.get("person_id"):
            return ab["person_id"]
        return next((x for x in v if isinstance(x, str) and len(x) == 36), None)

    def komentar(self, record_id: str, body: str, parent_id: str | None = None) -> dict:
        b = {"recordId": record_id, "body": body}
        if parent_id:
            b["parentId"] = parent_id
        return self.rpc("comments.create", b)

    def komentar_sejak(self, updated_since: str) -> list[dict]:
        """Semua komentar database sejak updated_since (semua halaman, cursor dengan updated_since yang sama)."""
        out, cursor = [], None
        while True:
            d = self.rpc("comments.list", {"database": self.db, "updated_since": updated_since, "limit": 100,
                                           "cursor": cursor})
            out += d.get("comments") or []
            cursor = d.get("next_cursor")
            if not cursor:
                return out

    def konteks_kartu(self, record_id: str) -> dict:
        kartu = self.get(record_id)
        return {**kartu, "comments": self.komentar_kartu(record_id)}

    def komentar_kartu(self, record_id: str) -> list[dict]:
        out, cursor = [], None
        while True:
            page = self.rpc("comments.list", {"recordId": record_id, "limit": 100, "cursor": cursor})
            out.extend(page.get("comments") or [])
            cursor = page.get("next_cursor")
            if not cursor:
                return out

    def gambar_kartu(self, record_id: str, nama: str, komentar_id: str | None = None) -> tuple[str, bytes]:
        body = {"recordId": record_id, "name": nama}
        if komentar_id:
            body["commentId"] = komentar_id
        else:
            self.get(record_id)
        return self.rpc("attachments.get", body, gambar=True)

    def kartu_saya(self) -> set[str]:
        """UUID semua kartu dalam cakupan bot ini (semua status)."""
        out, cursor = set(), None
        while True:
            d = self.rpc("records.list", {"database": self.db, "filter": {"handled_by": [self.me["handled_by"]]},
                                          "limit": 100, "cursor": cursor})
            out |= {r["id"] for r in d["records"] if self.mine(r)}
            cursor = d.get("next_cursor")
            if not cursor:
                return out

    # ── bantuan ──
    def field(self, rec: dict, key: str):
        name = self.k.get(key)
        v = (rec.get("fields") or {}).get(name) if name else None
        if isinstance(v, dict) and "start" in v:
            return v.get("start")
        if isinstance(v, list):
            return ", ".join(map(str, v))
        return v

    def is_status(self, rec: dict, key: str) -> bool:
        return str(self.field(rec, "status") or "").strip().lower() == self.st[key].lower()

    def rank(self, rec: dict):
        urut = CFG["notion"]["urutan_prioritas"]
        p = str(self.field(rec, "prioritas") or "").strip().lower()
        pr = next((i for i, name in enumerate(urut) if p.startswith(name)), len(urut))
        due = self.field(rec, "deadline") or "9999"
        return (pr, due, rec.get("updated_at") or "")

    def ringkas(self, rec: dict) -> dict:
        return {"id": rec["id"], "task_ref": rec.get("task_ref"), "judul": self.field(rec, "judul"),
                "status": self.field(rec, "status"), "prioritas": self.field(rec, "prioritas"),
                "deadline": self.field(rec, "deadline"), "url": rec.get("url")}


# ───────────────────────── Google Drive (rclone) ─────────────────────────
class Drive:
    """Satu folder per tugas di folder induk milik agen, nama folder = ID tugas (mis. PR-14)."""

    def __init__(self, agent: str):
        e = env()
        self.agent = agent.lower()
        self.parent = (instansi.cari(self.agent) or {}).get("drive_folder") or CFG["drive"]["folder_induk"].get(self.agent, "")
        self.remote = CFG["drive"]["rclone_remote"]
        self.local = e.get("KANTOR_DRIVE_DIR")  # mode tes: folder lokal
        self.hub = None if self.local else hub()  # laptop karyawan: upload lewat server

    def _rc(self, *args) -> str:
        if not self.parent:
            raise RuntimeError(f"Folder Google Drive untuk '{self.agent}' belum diatur: isi \"drive_folder\" (ID folder) "
                               "bot ini di instansi.json & pastikan remote rclone 'gdrive' sudah login (rclone config).")
        cmd = ["rclone", *args, "--drive-root-folder-id", self.parent]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        if r.returncode:
            raise RuntimeError(f"rclone gagal ({' '.join(args[:2])}): {r.stderr.strip()[-500:]}")
        return r.stdout

    def folder(self, name: str) -> str:
        """Buat (jika belum ada) folder <name> dan kembalikan link-nya."""
        if self.local:
            p = Path(self.local) / self.agent / name
            p.mkdir(parents=True, exist_ok=True)
            return p.resolve().as_uri()
        if self.hub:
            return self.hub.drive_folder(name)
        self._rc("mkdir", f"{self.remote}:{name}")
        for item in json.loads(self._rc("lsjson", f"{self.remote}:", "--dirs-only")):
            if item.get("Name") == name and item.get("ID"):
                return f"https://drive.google.com/drive/folders/{item['ID']}"
        raise RuntimeError(f"Folder Drive {name} tidak ditemukan setelah dibuat")

    def upload(self, name: str, paths: list[str]) -> list[str]:
        sent = []
        for raw in paths:
            src = Path(raw).expanduser().resolve()
            if not src.exists():
                raise FileNotFoundError(f"File tidak ada: {src}")
            if self.hub:
                self.hub.drive_upload(name, src)
            elif self.local:
                dst = Path(self.local) / self.agent / name / src.name
                (shutil.copytree(src, dst, dirs_exist_ok=True) if src.is_dir() else shutil.copy2(src, dst))
            elif src.is_dir():
                self._rc("copy", str(src), f"{self.remote}:{name}/{src.name}")
            else:
                self._rc("copy", str(src), f"{self.remote}:{name}")
            sent.append(src.name)
        return sent


# ───────────────────────── Alur kerja agen ─────────────────────────
def _discord(mem, channel: str, text: str):
    try:
        mem._notify_discord(channel, text)  # laptop karyawan: diteruskan lewat Hub
    except Exception:
        pass


def _locked(agent: str, ref: str | None, minutes: int = 60) -> bool:
    lock = ROOT / "karyawan" / agent / "workspace" / str(ref) / ".lock"
    return lock.exists() and (time.time() - lock.stat().st_mtime) < minutes * 60


def antrean(agent: str) -> dict:
    n = Notion(agent)
    todo = sorted(n.list([n.st["todo"]]), key=n.rank)
    jalan = n.list([n.st["jalan"]])
    return {"in_progress": [n.ringkas(r) for r in jalan],
            "to_do_urut_prioritas": [n.ringkas(r) for r in todo],
            "aturan": "Selesaikan dulu yang In progress. Lalu ambil To Do paling atas (prioritas tertinggi). "
                      "Status lain (Notes, Hold, Done, dll.) tidak boleh dikerjakan."}


def isi_tanggal(n: "Notion", rec: dict) -> str | None:
    """Due Date / End Date kosong → diisi tanggal hari ini (zona waktu laptop/server). Return catatan bila ditolak."""
    hari_ini = time.strftime("%Y-%m-%d")
    kosong = {n.k[k]: hari_ini for k in ("deadline", "end_date") if n.k.get(k) and not n.field(rec, k)}
    if not kosong:
        return None
    try:
        n.update(rec["id"], kosong)
        for nama in kosong:
            (rec.setdefault("fields", {}))[nama] = {"start": hari_ini}
        return None
    except NotionError as e:
        return f"{', '.join(kosong)} kosong tapi tidak bisa diisi otomatis ({e.message}). Anggap tenggatnya hari ini."


def ambil(mem, agent: str, record_id: str | None = None) -> dict:
    n, d = Notion(agent), Drive(agent)
    if not record_id:
        # Lewati tugas yang menunggu jawaban PM atau sedang dipegang sesi lain (kunci < 60 menit).
        blocked = {q["task_ref"] for q in mem.pending_questions() if q.get("task_ref")}
        selesai = {r["task_ref"] for r in mem.db.execute("SELECT task_ref FROM tasks WHERE status='done'")}
        bebas = lambda r: (r.get("task_ref") not in blocked | selesai  # noqa: E731
                           and not _locked(agent, r.get("task_ref")))
        jalan = [r for r in n.list([n.st["jalan"]]) if bebas(r)]
        todo = [r for r in sorted(n.list([n.st["todo"]]), key=n.rank) if r.get("task_ref") not in blocked]
        if not jalan and not todo:
            return {"status": "KOSONG", "pesan": "Tidak ada tugas To Do / In progress yang bisa dikerjakan. "
                                                 "Selesai, istirahat dulu.",
                    "menunggu_jawaban_pm": sorted(blocked),
                    "sudah_dikumpulkan_menunggu_pm": sorted(selesai & {r.get("task_ref") for r in
                                                                       n.list([n.st["jalan"]])})}
        record_id = (jalan or todo)[0]["id"]
    rec = n.get(record_id)
    baru = n.is_status(rec, "todo")
    if not (baru or n.is_status(rec, "jalan")):
        return {"status": "DILEWATI",
                "pesan": f"Status tugas '{n.field(rec, 'status')}', bukan To Do/In progress. Jangan dikerjakan."}
    ref = rec.get("task_ref") or rec["id"][:8]
    link = d.folder(ref)
    fields = {}
    if baru:
        fields[n.k["status"]] = n.st["jalan"]
    if (n.field(rec, "link_hasil") or "") != link:
        fields[n.k["link_hasil"]] = link
    if fields:
        n.update(rec["id"], fields)
    catatan_tanggal = isi_tanggal(n, rec)
    judul = n.field(rec, "judul") or ref
    brief = ((rec.get("briefing") or {}).get("text") or (rec.get("description") or {}).get("text") or "").strip()
    memori = mem.start_task(ref, judul, brief[:4000])
    kerja = ROOT / "karyawan" / agent / "workspace" / ref
    kerja.mkdir(parents=True, exist_ok=True)
    (kerja / ".lock").write_text(time.strftime("%Y-%m-%dT%H:%M:%S"))
    return {
        "status": "DIAMBIL",
        "record_id": rec["id"], "task_ref": ref, "judul": judul, "url": rec.get("url"),
        "semua_field": {k: v for k, v in (rec.get("fields") or {}).items() if v not in (None, "", [])},
        "brief": brief or "(briefing kosong — baca semua field; jika tetap tidak jelas, tanya PM)",
        "notes": rec.get("notes") or {"text": brief, "images": []},
        "folder_drive": link, "folder_kerja_lokal": str(kerja),
        **({"catatan_tanggal": catatan_tanggal} if catatan_tanggal else {}),
        "ingatan": memori,
        "instruksi": "Baca SELURUH brief, field, dan notes. Gunakan tugas_konteks untuk riwayat komentar kartu "
                     "dan kartu_gambar untuk membaca gambar. Kerjakan. Simpan hasil di folder_kerja_lokal, lalu panggil "
                     "tugas_kumpulkan. Jika ada yang memblokir, panggil tugas_butuh_info.",
    }


def _komentar_owner(mem, agent: str, n: Notion, rec: dict, isi: str, jenis: str, question_id: int | None = None):
    """Komentar di kartu yang me-mention owner kartu (notifikasi Workspace). Gagal kirim tidak menggagalkan kerja."""
    import komentar
    oid = n.owner_id(rec)
    try:
        return komentar.kirim(mem, agent, rec["id"], (f"@[user:{oid}] " if oid else "") + isi, jenis=jenis,
                              question_id=question_id, n=n)["komentar_id"]
    except Exception as e:
        mem.log_event(f"Komentar Notion gagal ({rec.get('task_ref')}): {e!r}", kind="notion_komentar")
        return None


def alasan_gagal(err: Exception) -> str | None:
    """Alasan sederhana untuk owner. None = kesalahan pemakaian tool oleh bot (tidak perlu dikabarkan)."""
    import socket
    if isinstance(err, (PermissionError, ValueError, KeyError, TypeError)):
        return None
    teks = str(err).lower()
    if isinstance(err, (urllib.error.URLError, TimeoutError, ConnectionError, socket.timeout)) or "tidak terjangkau" in teks:
        return "koneksi internet sedang putus"
    if type(err).__name__ == "HubError":
        return "server kantor sedang bermasalah"
    if isinstance(err, NotionError):
        if err.status >= 500 or err.status == 429:
            return "Notion sedang sibuk atau bermasalah"
        if err.code == "bukan_tugasmu":
            return None
        return "Notion menolak perubahan kartunya"
    if "rclone" in teks or "drive" in teks:
        return "hasil gagal diunggah ke Google Drive"
    if isinstance(err, FileNotFoundError):
        return "file hasilnya tidak ditemukan"
    return "ada kendala teknis"


def kabar_gagal(mem, agent: str, record_id: str, tahap: str, err: Exception) -> str | None:
    """Proses gagal → bot berkomentar di kartu & me-mention owner dengan bahasa sederhana (maks sekali / 30 menit
    per kartu per alasan). Return teks yang dikirim, atau None."""
    alasan = alasan_gagal(err)
    if not alasan or not record_id:
        return None
    mem.db.execute("CREATE TABLE IF NOT EXISTS kabar_gagal (record_id TEXT, alasan TEXT, at REAL)")
    if mem.db.execute("SELECT 1 FROM kabar_gagal WHERE record_id=? AND alasan=? AND at>?",
                      (record_id, alasan, time.time() - 1800)).fetchone():
        return None
    try:
        n = Notion(agent)
        rec = n.rpc("records.get", {"id": record_id})
        ref = rec.get("task_ref") or "Kartu ini"
        teks = f"{ref} gagal {tahap} karena {alasan}. Nanti dicoba lagi ya."
        oid = (instansi.owner().get("notion_person_id") if (instansi.muat().get("mode") == "laptop") else None) \
            or n.owner_id(rec)
        n.komentar(record_id, (f"@[user:{oid}] " if oid else "") + teks)
    except Exception:
        return None  # kalau internet putus, komentar pun tidak terkirim; server yang mengabari (detak berhenti)
    mem.db.execute("INSERT INTO kabar_gagal VALUES (?,?,?)", (record_id, alasan, time.time()))
    mem.db.commit()
    mem.log_event(f"Kabar gagal ke owner ({ref}): {teks} · {err!r}"[:500], task_ref=ref, kind="kabar_gagal")
    return teks


def kumpulkan(mem, agent: str, record_id: str, files: list[str], ringkasan: str) -> dict:
    n, d = Notion(agent), Drive(agent)
    rec = n.get(record_id)
    ref = rec.get("task_ref") or rec["id"][:8]
    judul = n.field(rec, "judul") or ref
    link = d.folder(ref)
    catatan = ROOT / "karyawan" / agent / "workspace" / ref / "RINGKASAN.md"
    catatan.parent.mkdir(parents=True, exist_ok=True)
    catatan.write_text(f"# {ref} — {judul}\n\nDikerjakan oleh {agent.capitalize()}.\n\n{ringkasan}\n")
    sent = d.upload(ref, [*files, str(catatan)] if str(catatan) not in files else files)
    extra = {n.k["link_hasil"]: link}
    if n.k.get("ringkasan"):
        extra[n.k["ringkasan"]] = ringkasan[:20000]
    gagal = n.set_status(rec["id"], "selesai", extra)
    mem.finish_task(ref, ringkasan, files=", ".join(sent), commits="", outcome="done")
    komentar_id = _komentar_owner(mem, agent, n, rec, f"hasil {ref} sudah siap dicek ya. {link}\n{ringkasan[:1500]}",
                                  jenis="laporan")
    (catatan.parent / ".lock").unlink(missing_ok=True)
    # Kabar perpindahan status (+ mention PM) dikirim n8n; di sini cukup laporan isinya.
    _discord(mem, "laporan", f"📝 Laporan {agent.capitalize()} untuk **{ref}** — {judul}\n📁 {link}\n{ringkasan[:1500]}"
                              + (f"\n⚠️ Status belum bisa dipindah otomatis: {gagal} — {{CEO}} tolong dipindah manual ya bos 🙏"
                                 if gagal else ""))
    return {"status": "TERKUMPUL", "task_ref": ref, "folder_drive": link, "file": sent,
            "komentar_notion": komentar_id or "(gagal dikirim, cek log)",
            "status_notion": n.st["selesai"] if not gagal else n.st["jalan"],
            "catatan_status": gagal or "",
            "pesan": "Hasil terkumpul. Lanjut cek tugas berikutnya (tugas_ambil)."
                     + (" Status masih In progress karena API menolak; PM sudah dikabari." if gagal else "")}


def butuh_info(mem, agent: str, record_id: str, pertanyaan: str, konteks: str = "",
               force: bool = False, reason: str = "") -> dict:
    n = Notion(agent)
    rec = n.get(record_id)
    ref = rec.get("task_ref") or rec["id"][:8]
    res = mem.ask_pm(pertanyaan, ref, konteks, force, reason)
    if res.get("status") == "PERLU_DITANYAKAN":
        # Hold kini wajib perintah owner, jadi status kartu TIDAK diubah. Pertanyaan dikirim sebagai komentar yang
        # me-mention owner kartu; balasan owner di thread itu otomatis tercatat sebagai jawaban Q-<id>.
        if n.k.get("ringkasan"):
            n.update(rec["id"], {n.k["ringkasan"]: f"Menunggu jawaban PM (Q-{res.get('question_id')}): {pertanyaan}"[:2000]})
        res["komentar_notion"] = _komentar_owner(mem, agent, n, rec, f"mau tanya dulu soal {ref} ya. {pertanyaan}",
                                                 jenis="pertanyaan", question_id=res.get("question_id"))
        res["status_notion"] = n.field(rec, "status")
        (ROOT / "karyawan" / agent / "workspace" / ref / ".lock").unlink(missing_ok=True)
        res["instruksi"] = ("Tugas DIBLOKIR sampai PM menjawab (Discord atau balasan komentar di kartu). Berhenti "
                            "mengerjakan tugas ini. Jika masih ada To Do lain, kerjakan itu dulu; jika tidak, selesai.")
    return res


# ── Keputusan PM atas kartu: Done / Hold / lanjut / revisi ─────────────────────────────────────────────────────
# Agen tidak pernah memindah ke Done atas inisiatif sendiri, tapi WAJIB nurut bila owner bilang oke/hold/lanjut/revisi.
KEPUTUSAN = {"done": ("done", ("selesai",)),
             "hold": ("tahan", ("todo", "jalan", "selesai", "revisi")),
             "lanjut": ("jalan", ("tahan",)),  # Workspace: Hold → In progress (Hold → To Do belum dibuka)
             "revisi": ("revisi", ("selesai",))}


def _permalink(row: dict) -> str | None:
    """Permalink pesan Discord (bukti perintah owner untuk Done/Hold)."""
    guild = os.environ.get("KANTOR_DISCORD_GUILD")  # tes
    if not guild:
        try:
            guild = json.loads((ROOT / "data" / "discord.json").read_text()).get("guild_id")
        except Exception:
            guild = None
    guild = guild or instansi.env().get("DISCORD_GUILD_ID")
    if guild and row.get("channel_id") and row.get("message_id") and str(row["message_id"]).isdigit():
        return f"https://discord.com/channels/{guild}/{row['channel_id']}/{row['message_id']}"
    return None


def putuskan(mem, agent: str, record_id: str, keputusan: str, pesan_id: int | None = None, catatan: str = "",
             komentar_id: str | None = None) -> dict:
    keputusan = (keputusan or "").strip().lower()
    if keputusan not in KEPUTUSAN:
        raise ValueError(f"keputusan harus salah satu dari: {', '.join(KEPUTUSAN)}")
    if not pesan_id and not komentar_id:
        raise ValueError("Sertakan pesan_id (pesan Discord owner) atau komentar_id (komentar owner di kartu).")
    n = Notion(agent)
    rec = n.get(record_id)
    ref = rec.get("task_ref") or rec["id"][:8]
    if komentar_id:
        import komentar
        k = komentar.get(mem, komentar_id)
        if not k:
            raise PermissionError(f"Komentar {komentar_id} tidak ada di kotak masukmu (komentar_masuk).")
        if k["peran"] != "owner":
            raise PermissionError("Keputusan Done/Hold/revisi hanya dari ownermu, bukan dari bot atau orang lain.")
        if k["record_id"] != rec["id"]:
            return {"status": "KONFIRMASI_DULU", "task_ref": ref,
                    "instruksi": f"Komentar owner itu ada di kartu lain, bukan {ref}. Jangan pindahkan; tanya dulu."}
        row = {"content": komentar.tampil(n, k["body"]), "konteks": ref}  # komentar di kartu itu = jelas kartunya
        bukti = {"owner_command_comment_id": komentar_id}
        sumber = f"komentar Notion {komentar_id}"
    else:
        row = mem.get_pm_message(int(pesan_id))
        if not row or row["agent"] != agent:
            raise PermissionError(f"Pesan {pesan_id} tidak ada atau bukan untukmu.")
        owner = instansi.owner_ids()
        if row.get("dari_bot") or (row.get("author_id") and owner and row["author_id"] not in owner):
            raise PermissionError("Keputusan Done/Hold/revisi hanya dari ownermu, bukan dari bot atau orang lain.")
        bukti = {"owner_command_ref": _permalink(row)}
        sumber = f"pesan #{pesan_id}"
    teks = f"{row.get('content', '')}\n{row.get('konteks', '')}".lower()
    tujuan, dari = KEPUTUSAN[keputusan]
    label = n.st[tujuan]
    if ref.lower() not in teks:
        return {"status": "KONFIRMASI_DULU", "task_ref": ref,
                "instruksi": f"Pesan PM tidak menyebut {ref} dan bukan balasan ke laporannya. Jangan pindahkan dulu. "
                             f"Balas singkat: '{ref} ya bos, aku pindah ke {label}?' lalu tunggu jawabannya."}
    sekarang = str(n.field(rec, "status") or "")
    boleh = [n.st[k] for k in dari]
    if sekarang.lower() not in [b.lower() for b in boleh]:
        return {"status": "TIDAK_SESUAI", "task_ref": ref, "status_sekarang": sekarang,
                "instruksi": f"{ref} sedang {sekarang}, jadi tidak bisa langsung ke {label} "
                             f"(hanya dari {', '.join(boleh)}). Sampaikan ke PM dan tanya maunya bagaimana."}
    if keputusan in ("done", "hold") and not any(bukti.values()):
        return {"status": "BUKTI_TIDAK_ADA", "task_ref": ref,
                "instruksi": "Permalink pesan Discord owner tidak bisa dibuat (guild/pesan tidak dikenal). Minta owner "
                             "menulis keputusannya sebagai komentar di kartu, lalu pakai komentar_id."}
    gagal = n.set_status(rec["id"], tujuan, bukti=bukti if keputusan in ("done", "hold") else None)
    lanjut = None
    if not gagal and keputusan == "revisi":
        lanjut = n.set_status(rec["id"], "jalan")  # Revision → In progress: langsung dikerjakan lagi
    if gagal:
        return {"status": "DITOLAK_NOTION", "task_ref": ref, "pesan": gagal,
                "instruksi": f"Workspace menolak {sekarang} → {label}: {gagal}. "
                             f"Kabari PM singkat bahwa {ref} perlu dipindah manual dulu."}
    if keputusan == "revisi":
        mem.db.execute("UPDATE tasks SET status='in_progress', outcome='revisi', updated_at=datetime('now') "
                       "WHERE task_ref=?", (ref,))
        mem.db.commit()
    mem.log_event(f"{ref}: {sekarang} → {label} atas perintah PM ({sumber}: {row.get('content', '')[:150]})"
                  + (f" · {catatan}" if catatan else ""), task_ref=ref, kind="keputusan_pm")
    instruksi = {
        "done": "Kartu sudah Done atas persetujuan PM. Balas singkat bahwa sudah dipindah.",
        "hold": "Kartu ditunda. Berhenti mengerjakannya sampai PM bilang lanjut. Balas singkat bahwa sudah di-hold.",
        "lanjut": "Kartu kembali In progress. Lanjutkan dengan tugas_ambil(record_id).",
        "revisi": ("Baca feedback PM (isi + konteks pesan), simpan pelajarannya dengan record_lesson, kerjakan versi "
                   "berikutnya, lalu tugas_kumpulkan lagi." +
                   (f" Catatan: status masih {label} karena {lanjut}" if lanjut else "")),
    }[keputusan]
    return {"status": "OK", "task_ref": ref, "dari": sekarang, "ke": label, "instruksi": instruksi}


def buat_tugas(mem, agent: str, komentar_id: str, judul: str, brief: str, prioritas: str = "",
               tenggat: str = "") -> dict:
    """Bot membuat kartu To Do BARU untuk DIRINYA SENDIRI (API hanya mengizinkan Handled By = bot pemegang token),
    mis. saat diminta membantu/dioper dari kartu bot lain. Wajib atas komentar OWNER bot ini:
      - peminta = owner (mis. Devina untuk Rina/Budi) → langsung dibuat;
      - peminta bukan owner (mis. Devina meminta Rusdi milik Faiz) → PERLU_IZIN_OWNER: balas 'siap', mention
        owner, tunggu 'ya' → panggil lagi dengan komentar_id balasan owner itu.
    Satu komentar = satu kartu (dipanggil ulang tidak membuat dobel)."""
    import uuid
    import komentar
    k = komentar.get(mem, komentar_id)
    if not k:
        raise PermissionError(f"Komentar {komentar_id} tidak ada di kotak masukmu (komentar_masuk).")
    n = Notion(agent)
    try:  # kartu asal biasanya milik bot lain → token ini tidak boleh membacanya; cukup tautannya
        sumber = n.get(k["record_id"]) if k.get("record_id") else {}
    except NotionError:
        sumber = {"id": k.get("record_id")}
    ref = sumber.get("task_ref") or "kartu asal"
    if k["peran"] != "owner":
        o = n.assigned_by or instansi.owner() or {}
        return {"status": "PERLU_IZIN_OWNER", "peminta": k.get("author_nama"), "owner": o.get("nama"),
                "instruksi": f"Permintaan dari {k.get('author_nama')} (bukan ownermu). Balas dengan komentar_balas: "
                             f"'Siap, aku bantu. @{o.get('nama', 'owner')} boleh aku proses?' (mention=[\"{o.get('nama', '')}\"]). "
                             "Tunggu jawaban owner. Bila owner setuju, panggil tugas_buat lagi dengan komentar_id "
                             "balasan owner. Bila owner menolak, sampaikan ke peminta dengan sopan."}
    owner = n.owner_id(sumber if sumber.get("fields") else None) or k.get("author_id")
    rid = str(uuid.uuid5(uuid.NAMESPACE_URL, f"kantor-ai/{agent}/{komentar_id}"))  # idempoten
    tautan = f"{n.base}/r/{sumber['id']}" if sumber.get("id") else ""
    isi = (f"{brief.strip()}\n\n---\nDioper dari **{ref}** {tautan} atas permintaan {k.get('author_nama')} "
           f"(komentar {komentar_id}):\n> {komentar.tampil(n, k['body'])[:1500]}")
    body = {"database": n.db, "id": rid, "prompt_name": judul.strip()[:300], "briefing": isi, "assigned_by": [owner]}
    if prioritas:
        body["priority"] = prioritas
    body["due_date"] = tenggat or time.strftime("%Y-%m-%d")  # tenggat kosong → hari ini
    n.rpc("records.create", body)
    baru = n.get(rid)
    ref_baru = baru.get("task_ref") or rid[:8]
    try:
        n.komentar(k["record_id"], f"Kartu baru {ref_baru} sudah dibuat untuk aku kerjakan: {judul.strip()[:120]}",
                   parent_id=k.get("parent_id") or komentar_id)
    except Exception:
        pass
    komentar.tandai(mem, komentar_id)
    return {"status": "DIBUAT", "task_ref": ref_baru, "record_id": rid, "url": f"{n.base}/r/{rid}",
            "lanjut": "Kartu masuk To Do milikmu. Ambil dengan tugas_ambil() seperti tugas biasa."}
