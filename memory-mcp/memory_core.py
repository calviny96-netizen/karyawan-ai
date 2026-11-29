"""Inti memori kantor AI: penyimpanan SQLite + pencarian FTS5.

Dipakai bersama oleh:
  - server.py  (MCP stdio server yang dipanggil Claude Code / Codex)
  - cli.py     (hook auto-konteks + perintah admin untuk PM)

Tidak ada dependensi selain Python standar.
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = ROOT / "data" / "office.db"

# Ambang kemiripan pertanyaan (rasio kata kunci pertanyaan baru yang
# ditemukan di pertanyaan/keputusan lama).
STRONG_MATCH = 0.6
WEAK_MATCH = 0.35

STOPWORDS = set(
    """
    yang dan di ke dari untuk dengan pada ini itu atau juga apa apakah bagaimana
    gimana kapan mana siapa kenapa mengapa adalah akan sudah belum bisa harus
    perlu mau ingin saya kamu kita kami dia mereka anda pak bu mas mbak tolong
    mohon ya tidak bukan jadi kalau jika agar supaya karena oleh sebagai dalam
    tentang seperti lebih kurang saja aja dong sih nih kan lah pun para tiap
    setiap semua ada pakai pake gunakan menggunakan buat bikin
    the a an and or of to in on for with is are be should do does what which
    how when where why who use using we you i it this that please
    """.split()
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY,
    task_ref TEXT UNIQUE NOT NULL,
    agent TEXT,
    title TEXT NOT NULL,
    description TEXT DEFAULT '',
    status TEXT DEFAULT 'in_progress',      -- in_progress | done | blocked
    summary TEXT DEFAULT '',
    files TEXT DEFAULT '',
    commits TEXT DEFAULT '',
    outcome TEXT DEFAULT '',
    created_at TEXT, updated_at TEXT
);
CREATE TABLE IF NOT EXISTS questions (
    id INTEGER PRIMARY KEY,
    agent TEXT, task_ref TEXT,
    question TEXT NOT NULL,
    context TEXT DEFAULT '',
    answer TEXT,
    answered_by TEXT,
    status TEXT DEFAULT 'pending',          -- pending | answered
    asked_at TEXT, answered_at TEXT
);
CREATE TABLE IF NOT EXISTS decisions (
    id INTEGER PRIMARY KEY,
    agent TEXT, task_ref TEXT,
    topic TEXT NOT NULL,
    decision TEXT NOT NULL,
    rationale TEXT DEFAULT '',
    decided_by TEXT DEFAULT 'PM',
    status TEXT DEFAULT 'active',           -- active | superseded
    superseded_by INTEGER,
    created_at TEXT
);
CREATE TABLE IF NOT EXISTS lessons (
    id INTEGER PRIMARY KEY,
    agent TEXT, task_ref TEXT,
    lesson TEXT NOT NULL,
    created_at TEXT
);
CREATE TABLE IF NOT EXISTS pm_profile (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    source TEXT DEFAULT '',
    updated_at TEXT
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY,
    agent TEXT, task_ref TEXT,
    kind TEXT DEFAULT 'note',
    content TEXT NOT NULL,
    created_at TEXT
);
-- Aset kerja yang berkelanjutan (skema SQLite, prompt, template PDF, dll.) per klien, berversi.
CREATE TABLE IF NOT EXISTS assets (
    id INTEGER PRIMARY KEY,
    agent TEXT, task_ref TEXT,
    klien TEXT DEFAULT '', nama TEXT NOT NULL, jenis TEXT DEFAULT 'lainnya',
    versi INTEGER DEFAULT 1, path TEXT DEFAULT '', link TEXT DEFAULT '',
    deskripsi TEXT DEFAULT '', kata_kunci TEXT DEFAULT '',
    status TEXT DEFAULT 'active',           -- active | superseded
    created_at TEXT
);
-- Mention PM di Discord (semua channel kantor) yang harus dipahami & dibalas agen.
CREATE TABLE IF NOT EXISTS pm_messages (
    id INTEGER PRIMARY KEY,
    agent TEXT NOT NULL,                    -- agen yang di-mention
    channel_id TEXT, channel_name TEXT, message_id TEXT, author TEXT,
    content TEXT NOT NULL,
    konteks TEXT DEFAULT '',                -- pesan yang dibalas + beberapa pesan sebelumnya
    lampiran TEXT DEFAULT '[]',             -- JSON [{filename,url,...}]
    penerima_lain TEXT DEFAULT '',          -- agen lain yang juga di-mention
    status TEXT DEFAULT 'pending',          -- pending | handled
    jenis TEXT DEFAULT '', ringkasan TEXT DEFAULT '', reply_msg_id TEXT,
    created_at TEXT, handled_at TEXT,
    UNIQUE(agent, message_id)
);
-- Indeks teks gabungan untuk semua jenis ingatan.
CREATE VIRTUAL TABLE IF NOT EXISTS memory_fts USING fts5(
    kind UNINDEXED, ref_id UNINDEXED, body,
    tokenize = 'unicode61 remove_diacritics 2'
);
"""


def now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def _stem(word: str) -> str:
    # Stemming ringan Bahasa Indonesia: buang akhiran umum.
    for suf in ("nya", "kan", "lah", "an", "i"):
        if len(word) > len(suf) + 3 and word.endswith(suf):
            return word[: -len(suf)]
    return word


def keywords(text: str) -> list[str]:
    words = re.findall(r"[0-9a-zA-Z_]+", (text or "").lower())
    out: list[str] = []
    for w in words:
        if w in STOPWORDS or len(w) < 2:
            continue
        s = _stem(w)
        if s not in out:
            out.append(s)
    return out


def overlap(query_kw: list[str], text: str) -> float:
    """Rasio kata kunci query yang muncul (sebagai awalan) di teks."""
    if not query_kw:
        return 0.0
    doc = keywords(text)
    hit = 0
    for q in query_kw:
        if any(d.startswith(q) or q.startswith(d) for d in doc if len(d) >= 3 or d == q):
            hit += 1
    return hit / len(query_kw)


def _slugs_agen() -> list[str]:
    try:
        import instansi
        return instansi.slugs()
    except Exception:
        return ["rina", "budi"]


class Memory:
    def __init__(self, db_path: str | os.PathLike | None = None, agent: str | None = None):
        path = Path(db_path or os.environ.get("KARYAWAN_DB") or DEFAULT_DB)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(path), timeout=10)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript(SCHEMA)
        cols = {r[1] for r in self.db.execute("PRAGMA table_info(questions)")}
        if "discord_msg_id" not in cols:  # migrasi tahap 3
            self.db.execute("ALTER TABLE questions ADD COLUMN discord_msg_id TEXT")
            self.db.commit()
        pcols = {r[1] for r in self.db.execute("PRAGMA table_info(pm_messages)")}
        if "dari_bot" not in pcols:  # migrasi multi-owner: pesan dari bot tim lain
            self.db.execute("ALTER TABLE pm_messages ADD COLUMN dari_bot INTEGER DEFAULT 0")
            self.db.execute("ALTER TABLE pm_messages ADD COLUMN author_id TEXT DEFAULT ''")
            self.db.commit()
        self.agent = agent or os.environ.get("AGENT_NAME", "unknown")
        # Kirim ke Discord hanya untuk DB kantor asli (bukan DB tes), kecuali dipaksa.
        forced = os.environ.get("KARYAWAN_DISCORD")
        self.discord_enabled = (forced == "1") if forced is not None else (path.resolve() == DEFAULT_DB.resolve())

    def _notify_discord(self, channel: str, content: str) -> str | None:
        """Kirim pesan sebagai bot agen ini. Mengembalikan ID pesan, atau None."""
        if not self.discord_enabled or self.agent not in _slugs_agen():
            return None
        try:
            import kantor
            h = kantor.hub()
            if h:  # bot di laptop karyawan: tidak punya token Discord, dititipkan ke server
                return h.discord(channel, content)
        except Exception as e:
            self.last_discord_error = repr(e)
            return None
        try:
            import sys as _sys
            _sys.path.insert(0, str(ROOT / "discord"))
            from send import send  # type: ignore
            return send(self.agent, channel, content)["id"]
        except Exception as e:  # Discord mati tidak boleh menggagalkan kerja agen
            self.last_discord_error = repr(e)
            return None

    # ------------------------------------------------------------ util
    def _index(self, kind: str, ref_id: int, body: str) -> None:
        self.db.execute("DELETE FROM memory_fts WHERE kind=? AND ref_id=?", (kind, ref_id))
        self.db.execute(
            "INSERT INTO memory_fts(kind, ref_id, body) VALUES (?,?,?)", (kind, ref_id, body)
        )

    def _search(self, query: str, kinds: list[str] | None = None, limit: int = 20):
        kw = keywords(query)
        if not kw:
            return kw, []
        match = " OR ".join(f'"{k}"*' for k in kw)
        sql = "SELECT kind, ref_id, body, bm25(memory_fts) AS rank FROM memory_fts WHERE memory_fts MATCH ?"
        args: list = [match]
        if kinds:
            sql += f" AND kind IN ({','.join('?' * len(kinds))})"
            args += kinds
        sql += " ORDER BY rank LIMIT ?"
        args.append(limit)
        rows = self.db.execute(sql, args).fetchall()
        scored = [(overlap(kw, r["body"]), r["kind"], r["ref_id"]) for r in rows]
        scored.sort(key=lambda x: -x[0])
        return kw, scored

    def _row(self, kind: str, ref_id: int):
        table = {"task": "tasks", "question": "questions", "decision": "decisions",
                 "lesson": "lessons", "event": "events", "asset": "assets"}[kind]
        r = self.db.execute(f"SELECT * FROM {table} WHERE id=?", (ref_id,)).fetchone()
        return dict(r) if r else None

    # ------------------------------------------------------------ tugas
    def start_task(self, task_ref: str, title: str, description: str = "") -> dict:
        t = now()
        existing = self.db.execute("SELECT id FROM tasks WHERE task_ref=?", (task_ref,)).fetchone()
        if existing:
            self.db.execute(
                "UPDATE tasks SET title=?, description=?, status='in_progress', updated_at=? WHERE id=?",
                (title, description, t, existing["id"]),
            )
            tid = existing["id"]
        else:
            cur = self.db.execute(
                "INSERT INTO tasks(task_ref, agent, title, description, created_at, updated_at) VALUES (?,?,?,?,?,?)",
                (task_ref, self.agent, title, description, t, t),
            )
            tid = cur.lastrowid
        self._index("task", tid, f"{title}\n{description}")
        self.db.commit()
        ctx = self.context(f"{title} {description}", exclude_task=task_ref)
        return {"task_id": tid, "task_ref": task_ref, "context": ctx}

    def finish_task(self, task_ref: str, summary: str, files: str = "", commits: str = "",
                    outcome: str = "done") -> dict:
        r = self.db.execute("SELECT * FROM tasks WHERE task_ref=?", (task_ref,)).fetchone()
        if not r:
            return {"error": f"Tugas {task_ref} belum pernah di-start_task."}
        status = "done" if outcome in ("done", "selesai") else outcome
        self.db.execute(
            "UPDATE tasks SET summary=?, files=?, commits=?, outcome=?, status=?, updated_at=? WHERE id=?",
            (summary, files, commits, outcome, status, now(), r["id"]),
        )
        self._index("task", r["id"], f"{r['title']}\n{r['description']}\n{summary}\n{files}")
        self.db.commit()
        return {"ok": True, "task_ref": task_ref, "status": status}

    # ------------------------------------------------------------ tanya PM
    def ask_pm(self, question: str, task_ref: str = "", context: str = "",
               force: bool = False, reason: str = "") -> dict:
        if not force:
            kw, hits = self._search(question, ["question", "decision"])
            strong, weak = [], []
            for score, kind, ref_id in hits:
                row = self._row(kind, ref_id)
                if not row:
                    continue
                if kind == "question" and row["status"] != "answered":
                    continue
                if kind == "decision" and row["status"] != "active":
                    continue
                item = self._fmt_prior(kind, row, score)
                if score >= STRONG_MATCH:
                    strong.append(item)
                elif score >= WEAK_MATCH:
                    weak.append(item)
            if strong:
                return {
                    "status": "SUDAH_DIJAWAB",
                    "instruksi": "JANGAN bertanya ke PM. Gunakan jawaban di bawah, dan sebutkan "
                                 "sumbernya di laporan (mis. 'sesuai jawaban PM di tugas X').",
                    "jawaban_sebelumnya": strong[:3],
                }
            if weak:
                return {
                    "status": "MUNGKIN_SUDAH_DIJAWAB",
                    "instruksi": "Periksa jawaban mirip di bawah. Jika salah satu menjawab, pakai itu "
                                 "dan JANGAN bertanya. Jika konteksnya benar-benar berbeda, panggil "
                                 "ask_pm lagi dengan force=true dan isi 'reason' menjelaskan bedanya.",
                    "kandidat": weak[:3],
                }
        elif not reason.strip():
            return {"status": "DITOLAK",
                    "instruksi": "force=true wajib disertai 'reason': kenapa jawaban lama tidak berlaku."}

        cur = self.db.execute(
            "INSERT INTO questions(agent, task_ref, question, context, asked_at) VALUES (?,?,?,?,?)",
            (self.agent, task_ref, question, (context + (f"\n[alasan tanya ulang] {reason}" if reason else "")).strip(), now()),
        )
        qid = cur.lastrowid
        self._index("question", qid, question)
        self.db.commit()
        prefix = f"(Saya tanya ulang karena: {reason}) " if force else ""
        teks = f"❓ [Q-{qid}] {prefix}{question}"
        nama = self.agent.capitalize()
        pembuka = (f"{{CEO}} bos, {nama} mau nanya bentar nih 🙏" if not force
                   else f"{{CEO}} bos, maaf {nama} nanya lagi ya, kasusnya agak beda 🙏")
        msg_id = self._notify_discord(
            "tanya-pm",
            f"{pembuka}\n{teks}\n> tugas `{task_ref or '-'}`"
            + (f" · {context[:300]}" if context else "")
            + "\n-# reply aja pesan ini ya bos, nanti langsung kecatat 👌")
        if msg_id:
            self.db.execute("UPDATE questions SET discord_msg_id=? WHERE id=?", (msg_id, qid))
            self.db.commit()
        return {
            "status": "PERLU_DITANYAKAN",
            "question_id": qid,
            "discord": "terkirim ke #tanya-pm" if msg_id else "tidak dikirim ke Discord",
            "instruksi": "Pertanyaan ini baru" + (" dan sudah dikirim ke PM di Discord #tanya-pm" if msg_id else "")
                         + ". Tulis juga teks_untuk_pm di chat. Jika memblokir (keputusan berisiko) "
                         "BERHENTI dan tunggu; jika tidak, lanjut dengan asumsi yang disebut jelas. "
                         "Jawaban PM dari Discord otomatis tersimpan; jika PM menjawab di chat, WAJIB "
                         f"panggil record_answer(question_id={qid}, answer=...).",
            "teks_untuk_pm": teks,
        }

    def question_by_discord_msg(self, msg_id: str):
        r = self.db.execute("SELECT * FROM questions WHERE discord_msg_id=?", (msg_id,)).fetchone()
        return dict(r) if r else None

    def get_question(self, question_id: int):
        r = self.db.execute("SELECT * FROM questions WHERE id=?", (question_id,)).fetchone()
        return dict(r) if r else None

    def record_answer(self, question_id: int, answer: str, answered_by: str = "PM") -> dict:
        r = self.db.execute("SELECT * FROM questions WHERE id=?", (question_id,)).fetchone()
        if not r:
            return {"error": f"Pertanyaan Q-{question_id} tidak ditemukan."}
        self.db.execute(
            "UPDATE questions SET answer=?, answered_by=?, status='answered', answered_at=? WHERE id=?",
            (answer, answered_by, now(), question_id),
        )
        self._index("question", question_id, f"{r['question']}\n{answer}")
        self.db.commit()
        return {"ok": True, "question_id": question_id,
                "tips": "Jika jawaban ini berupa aturan umum, simpan juga dengan record_decision."}

    # ------------------------------------------------------------ keputusan, pelajaran, profil
    def record_decision(self, topic: str, decision: str, rationale: str = "", task_ref: str = "",
                        decided_by: str = "PM", supersedes_id: int | None = None) -> dict:
        cur = self.db.execute(
            "INSERT INTO decisions(agent, task_ref, topic, decision, rationale, decided_by, created_at) VALUES (?,?,?,?,?,?,?)",
            (self.agent, task_ref, topic, decision, rationale, decided_by, now()),
        )
        did = cur.lastrowid
        if supersedes_id:
            self.db.execute(
                "UPDATE decisions SET status='superseded', superseded_by=? WHERE id=?", (did, supersedes_id)
            )
        self._index("decision", did, f"{topic}\n{decision}\n{rationale}")
        self.db.commit()
        return {"ok": True, "decision_id": did, "menggantikan": supersedes_id}

    def record_lesson(self, lesson: str, task_ref: str = "") -> dict:
        cur = self.db.execute(
            "INSERT INTO lessons(agent, task_ref, lesson, created_at) VALUES (?,?,?,?)",
            (self.agent, task_ref, lesson, now()),
        )
        self._index("lesson", cur.lastrowid, lesson)
        self.db.commit()
        return {"ok": True, "lesson_id": cur.lastrowid}

    def set_pm_preference(self, key: str, value: str, source: str = "") -> dict:
        self.db.execute(
            "INSERT INTO pm_profile(key, value, source, updated_at) VALUES (?,?,?,?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value, source=excluded.source, updated_at=excluded.updated_at",
            (key, value, source, now()),
        )
        self.db.commit()
        return {"ok": True, "key": key}

    def register_asset(self, nama: str, jenis: str = "lainnya", klien: str = "", path: str = "",
                       deskripsi: str = "", kata_kunci: str = "", link: str = "", task_ref: str = "") -> dict:
        """Daftarkan/versikan aset. Aset aktif lama dengan (klien, nama) sama → superseded, versi +1."""
        old = self.db.execute("SELECT id, versi FROM assets WHERE lower(klien)=lower(?) AND lower(nama)=lower(?) "
                              "AND status='active' ORDER BY versi DESC LIMIT 1", (klien, nama)).fetchone()
        versi = (old["versi"] + 1) if old else 1
        if old:
            self.db.execute("UPDATE assets SET status='superseded' WHERE id=?", (old["id"],))
        cur = self.db.execute(
            "INSERT INTO assets(agent, task_ref, klien, nama, jenis, versi, path, link, deskripsi, kata_kunci, created_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (self.agent, task_ref, klien, nama, jenis, versi, path, link, deskripsi, kata_kunci, now()))
        self._index("asset", cur.lastrowid, f"{klien} {nama} {jenis} {deskripsi} {kata_kunci} {task_ref}")
        self.db.commit()
        return {"id": f"A-{cur.lastrowid}", "versi": versi, "menggantikan": f"A-{old['id']}" if old else None}

    def assets(self, klien: str = "") -> list[dict]:
        q = "SELECT * FROM assets WHERE status='active'" + (" AND lower(klien)=lower(?)" if klien else "") + \
            " ORDER BY klien, nama"
        return [self._fmt_prior("asset", dict(r), 1.0) for r in self.db.execute(q, (klien,) if klien else ())]

    # ------------------------------------------------------------ mention PM di Discord
    def record_pm_message(self, agent: str, channel_id: str, channel_name: str, message_id: str, author: str,
                          content: str, konteks: str = "", lampiran: list | None = None,
                          penerima_lain: str = "", dari_bot: bool = False, author_id: str = "") -> dict | None:
        cur = self.db.execute(
            "INSERT OR IGNORE INTO pm_messages(agent, channel_id, channel_name, message_id, author, content, konteks,"
            " lampiran, penerima_lain, created_at, dari_bot, author_id) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (agent, channel_id, channel_name, message_id, author, content, konteks,
             json.dumps(lampiran or [], ensure_ascii=False), penerima_lain, now(), int(dari_bot), author_id))
        self.db.commit()
        return {"id": cur.lastrowid} if cur.rowcount else None

    def pm_messages(self, agent: str, status: str = "pending") -> list[dict]:
        out = []
        for r in self.db.execute("SELECT * FROM pm_messages WHERE agent=? AND status=? ORDER BY id", (agent, status)):
            d = dict(r)
            d["lampiran"] = json.loads(d.get("lampiran") or "[]")
            out.append(d)
        return out

    def bot_chat_count(self, agent: str, channel_id: str, author_id: str, menit: int = 30) -> int:
        """Jumlah pesan bot lain → agen ini di channel yang sama dalam N menit terakhir (pengaman ping-pong)."""
        batas = (datetime.now(timezone.utc).astimezone() - timedelta(minutes=menit)).isoformat(timespec="seconds")
        return self.db.execute("SELECT COUNT(*) FROM pm_messages WHERE agent=? AND channel_id=? AND author_id=? "
                               "AND dari_bot=1 AND created_at>=?", (agent, channel_id, author_id, batas)).fetchone()[0]

    def get_pm_message(self, pesan_id: int) -> dict | None:
        r = self.db.execute("SELECT * FROM pm_messages WHERE id=?", (pesan_id,)).fetchone()
        return dict(r) if r else None

    def mark_pm_message(self, pesan_id: int, jenis: str, ringkasan: str, reply_msg_id: str | None) -> None:
        self.db.execute("UPDATE pm_messages SET status='handled', jenis=?, ringkasan=?, reply_msg_id=?, handled_at=?"
                        " WHERE id=?", (jenis, ringkasan, reply_msg_id, now(), pesan_id))
        self.db.commit()

    def log_event(self, content: str, task_ref: str = "", kind: str = "note") -> dict:
        cur = self.db.execute(
            "INSERT INTO events(agent, task_ref, kind, content, created_at) VALUES (?,?,?,?,?)",
            (self.agent, task_ref, kind, content, now()),
        )
        self._index("event", cur.lastrowid, content)
        self.db.commit()
        return {"ok": True, "event_id": cur.lastrowid}

    # ------------------------------------------------------------ recall & konteks
    def _fmt_prior(self, kind: str, row: dict, score: float) -> dict:
        if kind == "question":
            return {"jenis": "jawaban_PM", "id": f"Q-{row['id']}", "tugas": row["task_ref"],
                    "tanggal": (row["answered_at"] or "")[:10], "pertanyaan": row["question"],
                    "jawaban": row["answer"], "kemiripan": round(score, 2)}
        if kind == "decision":
            return {"jenis": "keputusan", "id": f"D-{row['id']}", "tugas": row["task_ref"],
                    "tanggal": (row["created_at"] or "")[:10], "topik": row["topic"],
                    "keputusan": row["decision"], "oleh": row["decided_by"], "kemiripan": round(score, 2)}
        if kind == "task":
            return {"jenis": "tugas", "ref": row["task_ref"], "judul": row["title"],
                    "status": row["status"], "ringkasan": row["summary"], "file": row["files"],
                    "commit": row["commits"], "tanggal": (row["updated_at"] or "")[:10],
                    "kemiripan": round(score, 2)}
        if kind == "asset":
            return {"jenis": "aset", "id": f"A-{row['id']}", "klien": row["klien"], "nama": row["nama"],
                    "tipe": row["jenis"], "versi": row["versi"], "path": row["path"], "link": row["link"],
                    "deskripsi": row["deskripsi"], "tugas": row["task_ref"],
                    "tanggal": (row["created_at"] or "")[:10], "kemiripan": round(score, 2)}
        if kind == "lesson":
            return {"jenis": "pelajaran", "id": f"L-{row['id']}", "tugas": row["task_ref"],
                    "pelajaran": row["lesson"], "kemiripan": round(score, 2)}
        return {"jenis": "catatan", "id": f"E-{row['id']}", "tugas": row["task_ref"],
                "isi": row["content"], "tanggal": (row["created_at"] or "")[:10],
                "kemiripan": round(score, 2)}

    def recall(self, query: str, kinds: list[str] | None = None, limit: int = 8,
               min_score: float = 0.2) -> list[dict]:
        _, hits = self._search(query, kinds, limit=40)
        out = []
        for score, kind, ref_id in hits:
            if score < min_score:
                continue
            row = self._row(kind, ref_id)
            if not row:
                continue
            if kind == "question" and row["status"] != "answered":
                continue
            if kind in ("decision", "asset") and row["status"] != "active":
                continue
            out.append(self._fmt_prior(kind, row, score))
            if len(out) >= limit:
                break
        return out

    def daily_digest(self, since_hours: int = 24) -> dict:
        """Bahan konsolidasi malam: semua yang terjadi dalam N jam terakhir."""
        from datetime import timedelta
        since = (datetime.now(timezone.utc).astimezone() - timedelta(hours=since_hours)).isoformat(timespec="seconds")
        q = lambda sql: [dict(r) for r in self.db.execute(sql, (since,))]  # noqa: E731
        return {
            "sejak": since,
            "tugas": q("SELECT task_ref, agent, title, status, summary, files, commits FROM tasks WHERE updated_at >= ?"),
            "tanya_jawab": q("SELECT id, agent, task_ref, question, answer, status FROM questions "
                             "WHERE asked_at >= ?1 OR answered_at >= ?1"),
            "keputusan_baru": q("SELECT id, task_ref, topic, decision, decided_by FROM decisions WHERE created_at >= ?"),
            "pelajaran_baru": q("SELECT id, agent, task_ref, lesson FROM lessons WHERE created_at >= ?"),
            "catatan": q("SELECT id, agent, task_ref, kind, content FROM events WHERE created_at >= ?"),
            "semua_keputusan_aktif": [dict(r) for r in self.db.execute(
                "SELECT id, topic, decision, task_ref, created_at FROM decisions WHERE status='active' ORDER BY topic")],
            "tugas_menggantung": [dict(r) for r in self.db.execute(
                "SELECT task_ref, agent, title, updated_at FROM tasks WHERE status='in_progress' ORDER BY updated_at")],
            "pertanyaan_belum_dijawab": self.pending_questions(),
            "profil_pm": self.pm_profile(),
        }

    def pm_profile(self) -> dict:
        return {r["key"]: r["value"] for r in self.db.execute("SELECT key, value FROM pm_profile ORDER BY key")}

    def pending_questions(self) -> list[dict]:
        return [dict(r) for r in self.db.execute(
            "SELECT id, agent, task_ref, question, asked_at FROM questions WHERE status='pending' ORDER BY id")]

    def context(self, query: str, exclude_task: str = "") -> dict:
        items = [i for i in self.recall(query, limit=12, min_score=0.25)
                 if not (i["jenis"] == "tugas" and i.get("ref") == exclude_task)]
        # Asosiasi: keputusan & jawaban PM dari tugas yang mirip ikut diingat,
        # walau kata-katanya tidak mirip dengan tugas baru.
        seen = {(i["jenis"], i.get("id")) for i in items}
        for t in [i for i in items if i["jenis"] == "tugas"][:3]:
            for r in self.db.execute(
                    "SELECT * FROM decisions WHERE task_ref=? AND status='active'", (t["ref"],)):
                it = self._fmt_prior("decision", dict(r), 0.0)
                it["via_tugas"] = t["ref"]
                if ("keputusan", it["id"]) not in seen:
                    items.append(it); seen.add(("keputusan", it["id"]))
            for r in self.db.execute(
                    "SELECT * FROM questions WHERE task_ref=? AND status='answered'", (t["ref"],)):
                it = self._fmt_prior("question", dict(r), 0.0)
                it["via_tugas"] = t["ref"]
                if ("jawaban_PM", it["id"]) not in seen:
                    items.append(it); seen.add(("jawaban_PM", it["id"]))
        return {
            "profil_pm": self.pm_profile(),
            "tugas_mirip": [i for i in items if i["jenis"] == "tugas"][:3],
            "jawaban_pm_terkait": [i for i in items if i["jenis"] == "jawaban_PM"][:5],
            "keputusan_terkait": [i for i in items if i["jenis"] == "keputusan"][:5],
            "pelajaran_terkait": [i for i in items if i["jenis"] == "pelajaran"][:3],
            "aset_terkait": [i for i in items if i["jenis"] == "aset"][:6],
            "pertanyaan_belum_dijawab": self.pending_questions()[:5],
        }

    def context_text(self, query: str) -> str:
        """Versi teks ringkas untuk disisipkan hook ke prompt agen."""
        c = self.context(query)
        lines: list[str] = []
        if c["profil_pm"]:
            lines.append("Preferensi PM: " + "; ".join(f"{k}: {v}" for k, v in c["profil_pm"].items()))
        for t in c["tugas_mirip"]:
            lines.append(f"- Tugas mirip {t['ref']} \"{t['judul']}\" [{t['status']}, {t['tanggal']}]"
                         + (f" → {t['ringkasan']}" if t["ringkasan"] else "")
                         + (f" | file: {t['file']}" if t["file"] else "")
                         + (f" | commit: {t['commit']}" if t["commit"] else ""))
        for q in c["jawaban_pm_terkait"]:
            lines.append(f"- Jawaban PM {q['id']} ({q['tanggal']}, tugas {q['tugas'] or '-'}): "
                         f"\"{q['pertanyaan']}\" → {q['jawaban']}")
        for d in c["keputusan_terkait"]:
            lines.append(f"- Keputusan {d['id']} [{d['topik']}]: {d['keputusan']} (oleh {d['oleh']}, {d['tanggal']})")
        for a in c["aset_terkait"]:
            lines.append(f"- Aset {a['id']} [{a['tipe']}] {a['klien'] or '-'} / {a['nama']} v{a['versi']}"
                         f" (tugas {a['tugas'] or '-'}): {a['path'] or a['link']}"
                         + (f" — {a['deskripsi'][:120]}" if a["deskripsi"] else ""))
        for l in c["pelajaran_terkait"]:
            lines.append(f"- Pelajaran {l['id']}: {l['pelajaran']}")
        for p in c["pertanyaan_belum_dijawab"]:
            lines.append(f"- ⏳ Q-{p['id']} belum dijawab PM: \"{p['question']}\"")
        if not lines:
            return ""
        return ("📋 KONTEKS DARI INGATAN KANTOR (otomatis, gunakan sebelum bertanya ke PM):\n"
                + "\n".join(lines))


def dumps(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=2)
