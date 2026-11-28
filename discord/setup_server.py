#!/usr/bin/env python3
"""Siapkan struktur server Discord kantor AI (aman dijalankan ulang).

  python3 discord/setup_server.py

Membaca token dari .env, membuat role @CEO (diberikan ke pemilik server),
kategori + channel, lalu menyimpan ID-nya ke data/discord.json.
"""

import json
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API = "https://discord.com/api/v10"


def load_env() -> dict:
    env = {}
    for line in (ROOT / ".env").read_text().splitlines():
        if "=" in line and not line.strip().startswith("#"):
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip()
    return env


ENV = load_env()
GUILD = ENV["DISCORD_GUILD_ID"]
TOKEN = ENV["RINA_BOT_TOKEN"]  # Rina punya izin Manage Channels/Roles

# Struktur kantor: (kategori, [(channel, topik)])
LAYOUT = [
    ("🏢 KANTOR AI", [
        ("pengumuman", "Tugas baru dari Notion diumumkan di sini (otomatis oleh n8n)."),
        ("tugas-rina", "Tiap tugas Rina = 1 thread, judul sama dengan kartu Notion."),
        ("tugas-budi", "Tiap tugas Budi = 1 thread, judul sama dengan kartu Notion."),
        ("tanya-pm", "Pertanyaan agen ke PM (Q-<id>). Balas di thread/reply agar tersimpan ke ingatan."),
        ("diskusi-tim", "Rina & Budi saling mention di sini (maks 4 balasan bot-ke-bot)."),
        ("laporan", "Hasil final & link deliverable."),
    ]),
    ("⚙️ SISTEM", [
        ("log-bot", "Status & error sistem, supaya channel utama bersih."),
    ]),
]


def api(method: str, path: str, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(API + path, data=data, method=method, headers={
        "Authorization": f"Bot {TOKEN}",
        "Content-Type": "application/json",
        "User-Agent": "DiscordBot (karyawan-ai, 0.1)",
    })
    for _ in range(5):
        try:
            with urllib.request.urlopen(req) as r:
                raw = r.read()
                return json.loads(raw) if raw else None
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(float(json.loads(e.read()).get("retry_after", 1)) + 0.2)
                continue
            raise RuntimeError(f"{method} {path} → {e.code}: {e.read().decode()[:300]}")
    raise RuntimeError("rate limited terus")


def main():
    guild = api("GET", f"/guilds/{GUILD}")
    owner = guild["owner_id"]
    out = {"guild_id": GUILD, "owner_id": owner, "roles": {}, "channels": {}, "categories": {}}

    # Role CEO untuk pemilik server (agen me-mention <@&CEO>)
    roles = {r["name"]: r for r in api("GET", f"/guilds/{GUILD}/roles")}
    ceo = roles.get("CEO") or api("POST", f"/guilds/{GUILD}/roles",
                                  {"name": "CEO", "color": 0xF1C40F, "hoist": True, "mentionable": True})
    out["roles"]["CEO"] = ceo["id"]
    try:
        api("PUT", f"/guilds/{GUILD}/members/{owner}/roles/{ceo['id']}")
    except RuntimeError as e:
        print("⚠️  Gagal memberi role CEO ke pemilik:", e)

    # Simpan ID role bot (otomatis dibuat Discord saat bot diundang)
    for name in ("Rina", "Budi"):
        if name in roles:
            out["roles"][name] = roles[name]["id"]

    existing = api("GET", f"/guilds/{GUILD}/channels")
    by_name = {(c["name"], c.get("parent_id")): c for c in existing}
    for cat_name, chans in LAYOUT:
        cat = next((c for c in existing if c["type"] == 4 and c["name"] == cat_name), None)
        if not cat:
            cat = api("POST", f"/guilds/{GUILD}/channels", {"name": cat_name, "type": 4})
            print("➕ kategori", cat_name)
        out["categories"][cat_name] = cat["id"]
        for ch_name, topic in chans:
            ch = by_name.get((ch_name, cat["id"]))
            if not ch:
                ch = api("POST", f"/guilds/{GUILD}/channels",
                         {"name": ch_name, "type": 0, "parent_id": cat["id"], "topic": topic})
                print("➕ #" + ch_name)
            out["channels"][ch_name] = ch["id"]

    (ROOT / "data").mkdir(exist_ok=True)
    (ROOT / "data" / "discord.json").write_text(json.dumps(out, indent=2, ensure_ascii=False))
    print("✅ Selesai. ID disimpan di data/discord.json")
    return out


if __name__ == "__main__":
    main()
