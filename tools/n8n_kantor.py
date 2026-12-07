#!/usr/bin/env python3
"""Buat env n8n untuk laptop ini dari instansi.json + .env → data/n8n.env (rahasia, chmod 600).

  python3 tools/n8n_kantor.py          # tulis data/n8n.env, lalu: docker compose up -d
  python3 tools/n8n_kantor.py --cek    # tampilkan ringkasan (tanpa rahasia)

Workflow umum untuk semua anggota tim: n8n/antrean-notion.tim.workflow.json (baca KANTOR_* di bawah).
Import sekali: lihat PANDUAN-TIM.md langkah 6 (docker cp … && docker exec kantor-n8n n8n import:workflow).
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(os.environ.get("KANTOR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "memory-mcp"))
import instansi  # noqa: E402


def nilai() -> dict:
    d, e = instansi.muat(), instansi.env()
    cfg = json.loads((ROOT / "data" / "discord.json").read_text())
    agen = d["agen"]
    o = d["owner"]
    role_owner = o.get("discord_role") or ""
    out = {
        "DISCORD_BOT_TOKEN": instansi.bot_token(agen[0]["slug"], e),
        "KANTOR_AGEN_JSON": json.dumps([{"slug": a["slug"], "nama": a["nama"], "pid": a.get("notion_person_id", ""),
                                         "handled_by": a.get("notion_handled_by", ""),
                                         "role": a.get("discord_role") or cfg.get("roles", {}).get(a["nama"], ""),
                                         "hook": instansi.webhook(a["slug"], e),
                                         "ab": [x for x in [a.get("assigned_by") or (d.get("notion") or {}).get("assigned_by"),
                                                            *(a.get("assigned_by_tambahan") or [])] if x]}
                                        for a in agen]),
        "KANTOR_OWNER_JSON": json.dumps({"user": o["discord_id"], "role": role_owner or None,
                                         "mention": f"<@&{role_owner}>" if role_owner else f"<@{o['discord_id']}>"}),
        "KANTOR_ASSIGNED_BY_JSON": json.dumps((d.get("notion") or {}).get("assigned_by")),
        "KANTOR_CH_PENGUMUMAN": cfg["channels"]["pengumuman"],
        "KANTOR_CH_LAPORAN": cfg["channels"]["laporan"],
        "NOTION_N8N_TOKEN": e.get("NOTION_N8N_TOKEN", ""),  # token "Baca tugas"; token bersama lama sudah dicabut
    }
    for a in agen:  # nama lama (workflow versi awal memakai $env.T3_WEBHOOK_<BOT>)
        out[f"T3_WEBHOOK_{a['slug'].upper()}"] = instansi.webhook(a["slug"], e)
    return out


if __name__ == "__main__":
    v = nilai()
    if "--cek" in sys.argv:
        for k, x in v.items():
            rahasia = k in ("DISCORD_BOT_TOKEN", "NOTION_N8N_TOKEN") or k.startswith("T3_WEBHOOK")
            print(f"{k} = {'(terisi)' if rahasia and x else '(KOSONG)' if not x else x if 'AGEN' not in k else '…'}")
        sys.exit(0)
    p = ROOT / "data" / "n8n.env"
    p.write_text("".join(f"{k}={x}\n" for k, x in v.items()))
    os.chmod(p, 0o600)
    kosong = [k for k, x in v.items() if not x and k != "KANTOR_ASSIGNED_BY_JSON"]
    print(f"✅ {p.relative_to(ROOT)} ditulis." + (f" ⚠️ Masih kosong: {', '.join(kosong)}" if kosong else ""))
    print("   Terapkan: docker compose up -d   (n8n dibuat ulang dengan env baru)")
