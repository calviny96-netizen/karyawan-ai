#!/usr/bin/env python3
"""Ingest data (mis. export WhatsApp / JSON AutoAudit) ke SQLite dengan mode APPEND atau UPSERT.

  python3 tools/wa_sqlite.py ingest  --db klien.db --table messages --mode upsert --key message_id --json rows.json
  python3 tools/wa_sqlite.py ingest  --db klien.db --table events   --mode append --json rows.jsonl
  python3 tools/wa_sqlite.py inspect --db klien.db            # tabel, kolom, PK, jumlah baris, riwayat ingest

Aturan:
  • append  → setiap baris jadi baris baru (log). Tambah --dedupe-key bila ingin menolak baris kembar.
  • upsert  → --key wajib (boleh gabungan: --key chat_id,message_id). Baris dengan key sama diperbarui;
              kolom yang tidak dikirim TIDAK dihapus (merge), kecuali --replace.
  • Kolom baru di data otomatis ditambahkan (ALTER TABLE ADD COLUMN). Tipe ditebak: INTEGER/REAL/TEXT;
    dict/list disimpan sebagai JSON TEXT.
  • Setiap ingest dicatat di tabel _ingest_log (waktu, tabel, mode, jumlah baris baru/diperbarui/dilewati).
Tanpa dependensi luar.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import datetime, timezone


def load_rows(path: str) -> list[dict]:
    raw = sys.stdin.read() if path == "-" else open(path, encoding="utf-8").read()
    raw = raw.strip()
    if not raw:
        return []
    if raw[0] == "[":
        rows = json.loads(raw)
    elif raw[0] == "{" and "\n" not in raw:
        obj = json.loads(raw)
        rows = obj.get("rows") or obj.get("data") or [obj]
    else:  # JSONL
        rows = [json.loads(line) for line in raw.splitlines() if line.strip()]
    return [r for r in rows if isinstance(r, dict)]


def sqltype(v) -> str:
    if isinstance(v, bool) or isinstance(v, int):
        return "INTEGER"
    if isinstance(v, float):
        return "REAL"
    return "TEXT"


def norm(v):
    if isinstance(v, (dict, list)):
        return json.dumps(v, ensure_ascii=False, sort_keys=True)
    if isinstance(v, bool):
        return int(v)
    return v


def q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def columns(db, table) -> dict:
    return {r[1]: r for r in db.execute(f"PRAGMA table_info({q(table)})")}


def ensure_table(db, table: str, rows: list[dict], keys: list[str]):
    sample = {}
    for r in rows:
        for k, v in r.items():
            if k not in sample or sample[k] is None:
                sample[k] = v
    cols = columns(db, table)
    if not cols:
        defs = [f"{q(k)} {sqltype(sample.get(k))}" for k in sample] + ["_ingested_at TEXT", "_updated_at TEXT"]
        if keys:
            missing = [k for k in keys if k not in sample]
            if missing:
                raise SystemExit(f"Key {missing} tidak ada di data")
            defs.append(f"PRIMARY KEY ({', '.join(q(k) for k in keys)})")
        else:
            defs.insert(0, "_rowid INTEGER PRIMARY KEY AUTOINCREMENT")
        db.execute(f"CREATE TABLE {q(table)} ({', '.join(defs)})")
        return
    for k, v in sample.items():
        if k not in cols:
            db.execute(f"ALTER TABLE {q(table)} ADD COLUMN {q(k)} {sqltype(v)}")
    for meta in ("_ingested_at", "_updated_at"):
        if meta not in cols:
            db.execute(f"ALTER TABLE {q(table)} ADD COLUMN {meta} TEXT")


def ingest(a):
    rows = load_rows(a.json)
    keys = [k.strip() for k in (a.key or "").split(",") if k.strip()]
    if a.mode == "upsert" and not keys:
        raise SystemExit("--key wajib untuk mode upsert")
    db = sqlite3.connect(a.db)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("""CREATE TABLE IF NOT EXISTS _ingest_log (id INTEGER PRIMARY KEY, at TEXT, tabel TEXT, mode TEXT,
                  sumber TEXT, baru INTEGER, diperbarui INTEGER, dilewati INTEGER, catatan TEXT)""")
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    baru = upd = skip = 0
    with db:
        if rows:
            ensure_table(db, a.table, rows, keys if a.mode == "upsert" else [])
        dedupe = [k.strip() for k in (a.dedupe_key or "").split(",") if k.strip()]
        for r in rows:
            r = {k: norm(v) for k, v in r.items()}
            if a.mode == "append":
                if dedupe and db.execute(
                        f"SELECT 1 FROM {q(a.table)} WHERE " + " AND ".join(f"{q(k)} IS ?" for k in dedupe),
                        [r.get(k) for k in dedupe]).fetchone():
                    skip += 1
                    continue
                r["_ingested_at"] = r["_updated_at"] = now
                db.execute(f"INSERT INTO {q(a.table)} ({', '.join(map(q, r))}) VALUES ({', '.join('?' * len(r))})",
                           list(r.values()))
                baru += 1
                continue
            where = " AND ".join(f"{q(k)} IS ?" for k in keys)
            kv = [r.get(k) for k in keys]
            if None in kv:
                skip += 1
                continue
            exists = db.execute(f"SELECT * FROM {q(a.table)} WHERE {where}", kv).fetchone()
            if not exists:
                r["_ingested_at"] = r["_updated_at"] = now
                db.execute(f"INSERT INTO {q(a.table)} ({', '.join(map(q, r))}) VALUES ({', '.join('?' * len(r))})",
                           list(r.values()))
                baru += 1
            else:
                fields = {k: v for k, v in r.items() if k not in keys}
                if a.replace:
                    allc = [c for c in columns(db, a.table) if c not in keys and not c.startswith("_")]
                    fields = {c: r.get(c) for c in allc}
                if fields:
                    fields["_updated_at"] = now
                    db.execute(f"UPDATE {q(a.table)} SET {', '.join(f'{q(k)}=?' for k in fields)} WHERE {where}",
                               [*fields.values(), *kv])
                upd += 1
        db.execute("INSERT INTO _ingest_log(at, tabel, mode, sumber, baru, diperbarui, dilewati, catatan) "
                   "VALUES (?,?,?,?,?,?,?,?)", (now, a.table, a.mode, a.json, baru, upd, skip, a.note or ""))
    print(json.dumps({"tabel": a.table, "mode": a.mode, "baru": baru, "diperbarui": upd, "dilewati": skip}))


def inspect(a):
    db = sqlite3.connect(a.db)
    out = {}
    for (t,) in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"):
        cols = [{"nama": r[1], "tipe": r[2], "pk": r[5]} for r in db.execute(f"PRAGMA table_info({q(t)})")]
        out[t] = {"baris": db.execute(f"SELECT count(*) FROM {q(t)}").fetchone()[0], "kolom": cols}
    print(json.dumps(out, ensure_ascii=False, indent=1))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("ingest")
    i.add_argument("--db", required=True)
    i.add_argument("--table", required=True)
    i.add_argument("--mode", choices=["append", "upsert"], required=True)
    i.add_argument("--key", help="kolom kunci untuk upsert, pisah koma")
    i.add_argument("--dedupe-key", help="append: tolak baris jika kolom ini sudah ada")
    i.add_argument("--replace", action="store_true", help="upsert: kolom yang tidak dikirim dikosongkan")
    i.add_argument("--json", required=True, help="file .json/.jsonl atau - untuk stdin")
    i.add_argument("--note", help="catatan untuk _ingest_log (mis. ID tugas)")
    s = sub.add_parser("inspect")
    s.add_argument("--db", required=True)
    a = p.parse_args()
    ingest(a) if a.cmd == "ingest" else inspect(a)


if __name__ == "__main__":
    main()
