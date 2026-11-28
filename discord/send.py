#!/usr/bin/env python3
"""Kirim pesan Discord sebagai bot agen.

  python3 discord/send.py rina pengumuman "Halo {CEO}!"

{CEO}, {RINA}, {BUDI} diganti dengan mention role yang sesuai.
"""

import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def env() -> dict:
    out = {}
    for line in (ROOT / ".env").read_text().splitlines():
        if "=" in line and not line.strip().startswith("#"):
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def send(agent: str, channel: str, content: str) -> dict:
    cfg = json.loads((ROOT / "data" / "discord.json").read_text())
    token = env()[f"{agent.upper()}_BOT_TOKEN"]
    for name, rid in cfg["roles"].items():
        content = content.replace("{" + name.upper() + "}", f"<@&{rid}>")
    ch = cfg["channels"].get(channel, channel)
    req = urllib.request.Request(
        f"https://discord.com/api/v10/channels/{ch}/messages",
        data=json.dumps({"content": content}).encode(), method="POST",
        headers={"Authorization": f"Bot {token}", "Content-Type": "application/json",
                 "User-Agent": "DiscordBot (karyawan-ai, 0.1)"})
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read())


if __name__ == "__main__":
    msg = send(sys.argv[1], sys.argv[2], " ".join(sys.argv[3:]))
    print("terkirim:", msg["id"])
