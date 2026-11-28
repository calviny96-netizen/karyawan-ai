"""Tahap 3: antrean tugas Notion (Auto Audit Workspace) + pengumpulan hasil ke Google Drive.

Tanpa dependensi Python luar. Drive memakai `rclone` (open source, remote "gdrive").
Konfigurasi: ../kantor.json (bukan rahasia) + ../.env (token):
    NOTION_RINA_TOKEN, NOTION_BUDI_TOKEN   → token "Baca dan ubah tugas milik agen"
    NOTION_N8N_TOKEN                       → token "Baca tugas" (dipakai n8n)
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
CFG = json.loads((ROOT / "kantor.json").read_text())


def env() -> dict:
    out = {}
    p = ROOT / ".env"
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
    """Satu token layanan (NOTION_TOKEN) untuk Rina & Budi; kode ini memastikan agen hanya
    menyentuh tugas yang Handled By dirinya."""

    def __init__(self, agent: str):
        e = env()
        self.agent = agent.lower()
        self.base = (e.get("KANTOR_NOTION_URL") or CFG["notion"]["base_url"]).rstrip("/")
        self.db = CFG["notion"]["database"]
        self.token = e.get(f"NOTION_{self.agent.upper()}_TOKEN") or e.get("NOTION_TOKEN")
        if not self.token:
            raise RuntimeError("Token Notion belum diisi di .env (NOTION_TOKEN).")
        self.k = CFG["notion"]["kolom"]
        self.st = CFG["notion"]["status"]
        a = instansi.cari(self.agent) or {}
        legacy = (CFG["notion"].get("agen") or {}).get(self.agent) or {}
        self.me = {"handled_by": a.get("notion_handled_by") or legacy.get("handled_by", ""),
                   "person_id": a.get("notion_person_id") or legacy.get("person_id", "")}
        if not (self.me["handled_by"] or self.me["person_id"]):
            raise RuntimeError(f"Agen '{self.agent}' belum punya identitas Notion (Handled By) di instansi.json.")
        # Kunci per owner: hanya kartu yang "Assigned By" orang ini (kolom person ATAU select lama "(Notion)").
        self.assigned_by = instansi.assigned_by()

    def rpc(self, method: str, body: dict):
        req = urllib.request.Request(f"{self.base}/api/rpc/{method}", method="POST",
                                     data=json.dumps(body).encode(), headers={
                                         "Authorization": f"Bearer {self.token}",
                                         "Content-Type": "application/json",
                                         "User-Agent": "kantor-ai/0.3"})
        for attempt in range(4):
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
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
        ab = self.assigned_by
        if not ab:
            return True
        f = rec.get("fields") or {}
        kunci = {str(x).strip().lower() for x in (ab.get("person_id"), ab.get("username"), ab.get("nama")) if x}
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
            sebab = ("bukan ditugaskan oleh " + (self.assigned_by or {}).get("nama", "?")) if not self.dari_pemberi_tugas(rec) \
                else f"bukan Handled By {self.agent}"
            raise NotionError(403, "bukan_tugasmu", f"Tugas {rec.get('task_ref')} {sebab}")
        return rec

    def update(self, rid: str, fields: dict, izin_pm: bool = False) -> dict:
        # Done TIDAK PERNAH otomatis: hanya lewat putuskan() dengan perintah eksplisit owner (izin_pm=True).
        if not izin_pm and str(fields.get(self.k["status"], "")).strip().lower() == "done":
            raise NotionError(403, "khusus_pm", "Status Done hanya atas perintah PM: pakai tugas_putuskan(keputusan='done').")
        return self.rpc("records.update", {"id": rid, "fields": {k: v for k, v in fields.items() if k}})

    def set_status(self, rid: str, key: str, extra: dict | None = None, izin_pm: bool = False) -> str | None:
        """Ubah status; jika API menolak perpindahan, field lain tetap disimpan. Return pesan gagal/None."""
        try:
            self.update(rid, {self.k["status"]: self.st[key], **(extra or {})}, izin_pm=izin_pm)
            return None
        except NotionError as e:
            if e.code != "invalid_transition":
                raise
            if extra:
                self.update(rid, extra)
            return e.message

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
            if self.local:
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
        mem._notify_discord(channel, text)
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
        "folder_drive": link, "folder_kerja_lokal": str(kerja),
        "ingatan": memori,
        "instruksi": "Baca SELURUH brief & field. Kerjakan. Simpan hasil di folder_kerja_lokal, lalu panggil "
                     "tugas_kumpulkan. Jika ada yang memblokir, panggil tugas_butuh_info.",
    }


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
    (catatan.parent / ".lock").unlink(missing_ok=True)
    # Kabar perpindahan status (+ mention PM) dikirim n8n; di sini cukup laporan isinya.
    _discord(mem, "laporan", f"📝 Laporan {agent.capitalize()} untuk **{ref}** — {judul}\n📁 {link}\n{ringkasan[:1500]}"
                              + (f"\n⚠️ Status belum bisa dipindah otomatis: {gagal} — {{CEO}} tolong dipindah manual ya bos 🙏"
                                 if gagal else ""))
    return {"status": "TERKUMPUL", "task_ref": ref, "folder_drive": link, "file": sent,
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
        extra = {n.k["ringkasan"]: f"Menunggu jawaban PM (Q-{res.get('question_id')}): {pertanyaan}"[:2000]} \
            if n.k.get("ringkasan") else None
        gagal = n.set_status(rec["id"], "butuh_info", extra)
        res["status_notion"] = n.field(rec, "status") if gagal else n.st["butuh_info"]
        (ROOT / "karyawan" / agent / "workspace" / ref / ".lock").unlink(missing_ok=True)
        res["instruksi"] = ("Tugas DIBLOKIR sampai PM menjawab di Discord. Berhenti mengerjakan tugas ini. "
                            "Jika masih ada To Do lain, kerjakan itu dulu; jika tidak, selesai dan tunggu.")
    return res


# ── Keputusan PM atas kartu: Done / Hold / lanjut / revisi ─────────────────────────────────────────────────────
# Agen tidak pernah memindah ke Done atas inisiatif sendiri, tapi WAJIB nurut bila owner bilang oke/hold/lanjut/revisi.
KEPUTUSAN = {"done": ("done", ("selesai",)),
             "hold": ("tahan", ("todo", "jalan", "selesai", "revisi")),
             "lanjut": ("jalan", ("tahan",)),  # Workspace: Hold → In progress (Hold → To Do belum dibuka)
             "revisi": ("revisi", ("selesai",))}


def putuskan(mem, agent: str, record_id: str, keputusan: str, pesan_id: int, catatan: str = "") -> dict:
    keputusan = (keputusan or "").strip().lower()
    if keputusan not in KEPUTUSAN:
        raise ValueError(f"keputusan harus salah satu dari: {', '.join(KEPUTUSAN)}")
    row = mem.get_pm_message(int(pesan_id))
    if not row or row["agent"] != agent:
        raise PermissionError(f"Pesan {pesan_id} tidak ada atau bukan untukmu.")
    owner = instansi.owner_ids()
    if row.get("dari_bot") or (row.get("author_id") and owner and row["author_id"] not in owner):
        raise PermissionError("Keputusan Done/Hold/revisi hanya dari ownermu, bukan dari bot atau orang lain.")
    n = Notion(agent)
    rec = n.get(record_id)
    ref = rec.get("task_ref") or rec["id"][:8]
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
    gagal = n.set_status(rec["id"], tujuan, izin_pm=(keputusan == "done"))
    lanjut = None
    if not gagal and keputusan == "revisi":
        lanjut = n.set_status(rec["id"], "jalan")  # Revision → In progress: langsung dikerjakan lagi
    if gagal:
        return {"status": "DITOLAK_NOTION", "task_ref": ref, "pesan": gagal,
                "instruksi": f"Token Notion belum diizinkan memindah {sekarang} → {label} (menunggu CTO). "
                             f"Kabari PM singkat bahwa {ref} perlu dipindah manual dulu."}
    if keputusan == "revisi":
        mem.db.execute("UPDATE tasks SET status='in_progress', outcome='revisi', updated_at=datetime('now') "
                       "WHERE task_ref=?", (ref,))
        mem.db.commit()
    mem.log_event(f"{ref}: {sekarang} → {label} atas perintah PM (pesan #{pesan_id}: {row.get('content', '')[:150]})"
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
