"""Konfigurasi PER LAPTOP (satu owner, 1–5 bot) — instansi.json di root (tidak di-commit).

Mesin yang sama dipakai banyak anggota tim; yang membedakan tiap laptop hanya file ini + .env:
  owner       : manusia satu-satunya yang dipatuhi bot di Discord (Discord user ID)
  agen[]      : bot milik owner ini (slug, nama, runtime claude|codex, identitas Notion & Drive)
  notion      : kunci "Assigned By" — bot HANYA mengerjakan kartu yang ditugaskan oleh orang ini
Rahasia (token bot, token Notion, webhook T3) tetap di .env dengan nama <SLUG>_BOT_TOKEN, <SLUG>_APP_ID,
T3_WEBHOOK_<SLUG>, NOTION_TOKEN.

Tanpa instansi.json (instalasi lama) → dibentuk otomatis dari data/discord.json + kantor.json (Rina & Budi).
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

ROOT = Path(os.environ.get("KANTOR_ROOT") or Path(__file__).resolve().parent.parent)
FILE = Path(os.environ.get("KANTOR_INSTANSI") or ROOT / "instansi.json")
MAKS_AGEN = 5
RUNTIME = ("claude", "codex")


def slugify(nama: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "", nama.lower())  # tanpa tanda hubung: dipakai juga di nama env <SLUG>_BOT_TOKEN
    return s[:20] or "agen"


def _legacy() -> dict:
    disc, kj = {}, {}
    try:
        disc = json.loads((ROOT / "data" / "discord.json").read_text())
    except Exception:
        pass
    try:
        kj = json.loads((ROOT / "kantor.json").read_text())
    except Exception:
        pass
    notion_agen = (kj.get("notion") or {}).get("agen") or {}
    drive = (kj.get("drive") or {}).get("folder_induk") or {}
    agen = []
    for slug, rt in (("rina", "claude"), ("budi", "codex")):
        n = notion_agen.get(slug) or {}
        agen.append({"slug": slug, "nama": slug.capitalize(), "runtime": rt,
                     "notion_handled_by": n.get("handled_by", ""), "notion_person_id": n.get("person_id", ""),
                     "drive_folder": drive.get(slug, ""), "discord_role": (disc.get("roles") or {}).get(slug.capitalize(), "")})
    return {"versi": 1, "owner": {"nama": "PM", "discord_id": disc.get("owner_id", ""), "discord_role": (disc.get("roles") or {}).get("CEO", "")},
            "agen": agen, "notion": {"assigned_by": None}}


def muat() -> dict:
    if FILE.exists():
        d = json.loads(FILE.read_text())
    else:
        d = _legacy()
    agen = d.get("agen") or []
    if len(agen) > MAKS_AGEN:
        raise ValueError(f"Maksimal {MAKS_AGEN} bot per laptop (instansi.json berisi {len(agen)}).")
    return d


def simpan(d: dict) -> None:
    if len(d.get("agen") or []) > MAKS_AGEN:
        raise ValueError(f"Maksimal {MAKS_AGEN} bot per laptop.")
    FILE.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n")


def agen() -> list[dict]:
    return muat().get("agen") or []


def slugs() -> list[str]:
    return [a["slug"] for a in agen()]


def cari(slug: str) -> dict | None:
    return next((a for a in agen() if a["slug"] == (slug or "").lower()), None)


def owner() -> dict:
    return muat().get("owner") or {}


def owner_ids() -> set[str]:
    o = owner()
    return {x for x in [o.get("discord_id"), *(o.get("discord_id_tambahan") or [])] if x}


def assigned_by() -> dict | None:
    """{'nama': 'Devina', 'username': 'devina', 'person_id': '...'} atau None (tanpa kunci)."""
    return (muat().get("notion") or {}).get("assigned_by") or None


def env() -> dict:
    out = {}
    p = Path(os.environ.get("KANTOR_ENV_FILE") or ROOT / ".env")  # tes: arahkan ke file tiruan
    if p.exists():
        for line in p.read_text().splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                out[k.strip()] = v.strip()
    return out


def bot_token(slug: str, e: dict | None = None) -> str:
    return (e or env()).get(f"{slug.upper().replace('-', '_')}_BOT_TOKEN", "")


def app_id(slug: str, e: dict | None = None) -> str:
    return (e or env()).get(f"{slug.upper().replace('-', '_')}_APP_ID", "")


def webhook(slug: str, e: dict | None = None) -> str:
    return (e or env()).get(f"T3_WEBHOOK_{slug.upper().replace('-', '_')}", "")
