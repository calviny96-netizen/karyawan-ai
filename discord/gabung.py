#!/usr/bin/env python3
"""Gabungkan bot laptop ini ke server Discord kantor BERSAMA (dijalankan setelah bot diundang admin).

  python3 discord/gabung.py

Untuk setiap bot di instansi.json:
  • cari role bot (dibuat otomatis Discord saat bot diundang) → simpan sebagai discord_role (dipakai untuk mention)
  • buat channel #tugas-<bot> di kategori "🏢 KANTOR AI" bila belum ada
Lalu data/discord.json diperbarui (channel bersama + channel tugas milikmu). Tidak mengubah channel orang lain.
"""
from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "memory-mcp"))
import instansi  # noqa: E402

API = "https://discord.com/api/v10"
KATEGORI = "🏢 KANTOR AI"


def api(token: str, method: str, path: str, body=None):
    req = urllib.request.Request(API + path, data=json.dumps(body).encode() if body is not None else None, method=method,
                                 headers={"Authorization": f"Bot {token}", "Content-Type": "application/json",
                                          "User-Agent": "DiscordBot (karyawan-ai, 0.2)"})
    for _ in range(5):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                raw = r.read()
                return json.loads(raw) if raw else None
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(float(json.loads(e.read()).get("retry_after", 1)) + 0.2)
                continue
            raise RuntimeError(f"{method} {path} → {e.code}: {e.read().decode()[:200]}") from None
    raise RuntimeError("rate limit terus")


def main() -> None:
    env = instansi.env()
    d = instansi.muat()
    p = ROOT / "data" / "discord.json"
    cfg = json.loads(p.read_text()) if p.exists() else json.loads((ROOT / "bersama" / "discord-server.json").read_text())
    guild = cfg["guild_id"]
    for a in d["agen"]:
        tok, app = instansi.bot_token(a["slug"], env), instansi.app_id(a["slug"], env)
        if not tok:
            print(f"⚠️  {a['nama']}: token belum ada di .env — lewati")
            continue
        try:
            roles = api(tok, "GET", f"/guilds/{guild}/roles")
        except RuntimeError as e:
            print(f"❌ {a['nama']} belum ada di server ({e}). Minta admin membuka link undangan bot ini dulu.")
            continue
        role = next((r for r in roles if (r.get("tags") or {}).get("bot_id") == app), None)
        if role:
            a["discord_role"] = role["id"]
            cfg.setdefault("roles", {})[a["nama"]] = role["id"]
            print(f"✓ role @{role['name']} untuk {a['nama']}")
        chans = api(tok, "GET", f"/guilds/{guild}/channels")
        nama_ch = f"tugas-{a['slug']}"
        ch = next((c for c in chans if c["name"] == nama_ch), None)
        if not ch:
            kat = next((c for c in chans if c["type"] == 4 and c["name"] == KATEGORI), None)
            try:
                ch = api(tok, "POST", f"/guilds/{guild}/channels", {
                    "name": nama_ch, "type": 0, "parent_id": kat["id"] if kat else None,
                    "topic": f"Tugas {a['nama']} (milik {d['owner'].get('nama', 'owner')}) — 1 tugas = 1 thread."})
                print(f"➕ #{nama_ch}")
            except RuntimeError as e:
                print(f"⚠️  tidak bisa membuat #{nama_ch} ({e}) — minta admin membuatnya")
                continue
        cfg.setdefault("channels", {})[nama_ch] = ch["id"]
    cfg["owner_id"] = d["owner"]["discord_id"]
    p.parent.mkdir(exist_ok=True)
    p.write_text(json.dumps(cfg, indent=1, ensure_ascii=False))
    instansi.simpan(d)
    print("✅ data/discord.json & instansi.json diperbarui. Nyalakan ulang kantor agar listener membaca channel baru.")


if __name__ == "__main__":
    main()
