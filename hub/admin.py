#!/usr/bin/env python3
"""Admin Hub kantor (dijalankan di SERVER): daftarkan bot yang bekerja di laptop karyawan.

  python3 hub/admin.py tambah rusdi --owner faiz [--assigned-by faiz] [--runtime claude|codex] [--discord-id 123]
  python3 hub/admin.py daftar
  python3 hub/admin.py kode-baru rusdi      # kode lama langsung tidak berlaku
  python3 hub/admin.py cabut rusdi          # bot berhenti dilayani Hub
  python3 hub/admin.py url https://hub.contoh.com   # alamat publik Hub (Cloudflare Tunnel)

Nama bot, owner, dan pemberi tugas dicari otomatis dari pengguna Workspace (users.list), misalnya
"rusdi" → "Rusdi - Karyawan AI". Kode kantor hanya tampil SEKALI; yang disimpan hanya sidiknya.
"""
from __future__ import annotations

import argparse
import re
import secrets
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hub  # noqa: E402
import kantor  # noqa: E402
import instansi  # noqa: E402


def pencari() -> "kantor.Notion":
    """Token bot server mana pun bisa membaca users.list."""
    for a in instansi.agen():
        try:
            return kantor.Notion(a["slug"])
        except RuntimeError:
            continue
    sys.exit("Server belum punya token bot Notion untuk mencari pengguna Workspace.")


def kode_baru() -> str:
    return "kk_" + secrets.token_urlsafe(24)


def cetak_kode(slug: str, kode: str) -> None:
    url = hub.muat().get("url_publik") or "https://<alamat-hub>"
    print(f"\n  Kode kantor {slug} (tampil sekali, kirim ke ownernya lewat chat pribadi):\n\n    {kode}\n")
    print("  Yang dijalankan owner di laptopnya (Terminal):\n")
    print(f"    curl -fsSL {url}/pasang.sh | bash\n")


def tambah(a) -> None:
    slug = instansi.slugify(a.slug)
    d = hub.muat()
    if slug in d["bot"] and not d["bot"][slug].get("dicabut"):
        sys.exit(f"Bot '{slug}' sudah terdaftar. Pakai kode-baru kalau kodenya hilang.")
    if slug in instansi.slugs():
        sys.exit(f"'{slug}' adalah bot server ini sendiri, bukan bot laptop.")
    n = pencari()
    bot, owner = n.cari_user(a.bot or slug), n.cari_user(a.owner)
    pemberi = n.cari_user(a.assigned_by or a.owner)
    for label, u, q in (("Bot", bot, a.bot or slug), ("Owner", owner, a.owner), ("Assigned By", pemberi, a.assigned_by or a.owner)):
        if not u:
            sys.exit(f"{label} '{q}' tidak ditemukan di pengguna Workspace. Minta CTO menambahkannya dulu.")
    nama = re.split(r"\s*[-–]\s*karyawan", bot["name"], flags=re.I)[0].strip() or slug.capitalize()
    kode = kode_baru()
    d["bot"][slug] = {
        "nama": nama, "runtime": a.runtime, "kode_sha256": hub.sidik(kode), "dibuat_at": time.time(),
        "notion_handled_by": bot["name"], "notion_person_id": bot["id"],
        "owner": {"nama": owner["name"], "notion_person_id": owner["id"], "discord_id": a.discord_id or ""},
        "assigned_by": {"nama": pemberi["name"], "username": pemberi.get("username", ""), "person_id": pemberi["id"]},
        "notion_token": "", "t3_webhook": "", "drive_folder": "",
    }
    hub.simpan(d)
    if bot.get("account_type") != "bot":
        print(f"  ⚠️  Di Workspace, '{bot['name']}' masih bertipe manusia. Minta CTO mengubahnya jadi bot.")
    print(f"✅ {nama} terdaftar: owner {owner['name']}, hanya mengerjakan kartu Handled By {bot['name']} "
          f"dan Assigned By {pemberi['name']}.")
    cetak_kode(slug, kode)


def daftar(_a) -> None:
    d = hub.muat()
    if not d["bot"]:
        print("Belum ada bot laptop. Tambah: python3 hub/admin.py tambah <bot> --owner <nama>")
    for slug, b in d["bot"].items():
        on = "🟢 online" if hub.online(b) else "⚫ offline"
        siap = "siap" if b.get("notion_token") and b.get("t3_webhook") else "belum dipasang di laptop"
        print(f"- {b['nama']} ({slug}) · owner {b['owner']['nama']} · {on} · {siap}"
              + (" · DICABUT" if b.get("dicabut") else ""))
    print(f"Alamat Hub: {d.get('url_publik') or '(belum diatur: python3 hub/admin.py url https://…)'}")


def ganti_kode(a) -> None:
    slug = instansi.slugify(a.slug)
    if slug not in hub.muat()["bot"]:
        sys.exit(f"Bot '{slug}' tidak terdaftar.")
    kode = kode_baru()
    hub.ubah_bot(slug, kode_sha256=hub.sidik(kode), dicabut=False)
    cetak_kode(slug, kode)


def cabut(a) -> None:
    slug = instansi.slugify(a.slug)
    hub.ubah_bot(slug, dicabut=True)
    print(f"⛔ {slug} dicabut. Laptopnya tidak bisa memakai Hub lagi.")


def url(a) -> None:
    d = hub.muat()
    d["url_publik"] = a.url.rstrip("/")
    hub.simpan(d)
    print("✅ Alamat Hub:", d["url_publik"])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    t = s.add_parser("tambah")
    t.add_argument("slug")
    t.add_argument("--owner", required=True)
    t.add_argument("--assigned-by")
    t.add_argument("--bot", help="nama/username bot di Workspace (default = slug)")
    t.add_argument("--runtime", choices=["claude", "codex"], default="claude")
    t.add_argument("--discord-id", default="")
    t.set_defaults(f=tambah)
    s.add_parser("daftar").set_defaults(f=daftar)
    k = s.add_parser("kode-baru")
    k.add_argument("slug")
    k.set_defaults(f=ganti_kode)
    c = s.add_parser("cabut")
    c.add_argument("slug")
    c.set_defaults(f=cabut)
    u = s.add_parser("url")
    u.add_argument("url")
    u.set_defaults(f=url)
    a = p.parse_args()
    a.f(a)
