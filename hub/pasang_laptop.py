#!/usr/bin/env python3
"""Pemasang bot di LAPTOP karyawan (dipanggil oleh pasang.sh dari Hub; bisa diulang untuk memperbarui).

Yang ditanyakan hanya:  1) token Notion bot (dari CTO)   2) link pembangun T3 (dibuat di T3 Code)
Kode kantor sudah ditanyakan pasang.sh. Discord, Drive, dan antrean ditangani server.
"""
from __future__ import annotations

import argparse
import getpass
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "memory-mcp"))
sys.path.insert(0, str(ROOT / "hub"))
sys.path.insert(0, str(ROOT / "tools"))
H, K, M, B, R = "\033[32m", "\033[33m", "\033[31m", "\033[1m", "\033[0m"


def tulis_env(nilai: dict) -> None:
    p = ROOT / ".env"
    baris = p.read_text().splitlines() if p.exists() else ["# RAHASIA laptop ini — jangan dibagikan."]
    ada = {x.split("=", 1)[0].strip(): i for i, x in enumerate(baris) if "=" in x and not x.lstrip().startswith("#")}
    for k, v in nilai.items():
        if k in ada:
            baris[ada[k]] = f"{k}={v}"
        else:
            baris.append(f"{k}={v}")
    p.write_text("\n".join(baris) + "\n")
    os.chmod(p, 0o600)


def baca_env() -> dict:
    p = ROOT / ".env"
    return dict(x.split("=", 1) for x in p.read_text().splitlines() if "=" in x and not x.startswith("#")) \
        if p.exists() else {}


def cek_aplikasi(runtime: str) -> None:
    print(f"\n{B}Cek aplikasi{R}")
    mesin = "claude" if runtime == "claude" else "codex"
    print(f"  {'✓' if shutil.which(mesin) else '✗'} {mesin}"
          + ("" if shutil.which(mesin) else f"  {K}→ pasang & login dulu: "
             + ("npm install -g @anthropic-ai/claude-code lalu jalankan: claude" if mesin == "claude"
                else "npm install -g @openai/codex lalu jalankan: codex login") + R))
    lad = Path(os.environ.get("LOCALAPPDATA", "~")).expanduser() / "Programs"
    t3 = any(Path(p).exists() for p in ("/Applications/T3 Code.app", "/Applications/T3 Code (Beta).app", "/opt/T3 Code",
                                       lad / "T3 Code", lad / "t3code", lad / "T3 Code (Beta)")) \
        or bool(shutil.which("t3code"))
    print(f"  {'✓' if t3 else '✗'} T3 Code" + ("" if t3 else f"  {K}→ unduh di https://github.com/pingdotgg/t3code/releases{R}"))


def layanan_windows(agen: Path) -> str:
    """Task Scheduler: jalan saat login, tanpa jendela (pythonw), dan langsung dinyalakan sekarang."""
    pyw = Path(sys.executable).with_name("pythonw.exe")
    py = pyw if pyw.exists() else Path(sys.executable)
    tr = f'"{py}" "{agen}"'
    subprocess.run(["schtasks", "/End", "/TN", "KantorAI-Agen"], capture_output=True)
    r = subprocess.run(["schtasks", "/Create", "/F", "/SC", "ONLOGON", "/RL", "LIMITED", "/TN", "KantorAI-Agen",
                        "/TR", tr], capture_output=True, text=True)
    if r.returncode:  # sebagian Windows butuh admin untuk ONLOGON → pakai folder Startup saja
        st = Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"
        (st / "KantorAI-Agen.cmd").write_text(f'@start "" {tr}\r\n')
        subprocess.Popen([str(py), str(agen)], cwd=str(ROOT), creationflags=0x00000008)  # DETACHED_PROCESS
        return "folder Startup Windows (KantorAI-Agen)"
    subprocess.run(["schtasks", "/Run", "/TN", "KantorAI-Agen"], capture_output=True)
    return "Task Scheduler Windows (KantorAI-Agen)"


def pintasan_perbarui(hub: str) -> str:
    """Ikon di Desktop: klik dua kali untuk memperbarui program (kode & token diambil dari .env, tanpa ditanya)."""
    desk = Path.home() / "Desktop"
    if not desk.exists():
        return ""
    if platform.system() == "Windows":
        f = desk / "Perbarui Kantor AI.cmd"
        f.write_text("@echo off\r\nset KANTOR_PERBARUI=1\r\npowershell -NoProfile -ExecutionPolicy Bypass -Command "
                     f'"irm {hub}/pasang.ps1 | iex"\r\npause\r\n')
    else:
        f = desk / "Perbarui Kantor AI.command"
        f.write_text(f"#!/bin/bash\nexport KANTOR_PERBARUI=1\ncurl -fsSL {hub}/pasang.sh | bash\n"
                     "read -n1 -p 'Selesai. Tekan tombol apa saja untuk menutup.'\n")
        os.chmod(f, 0o755)
    return str(f)


def pasang_layanan() -> str:
    """kantor-agen jalan otomatis di belakang layar (nyala lagi setelah laptop restart)."""
    py, agen, log = sys.executable, ROOT / "hub" / "agen.py", ROOT / "data" / "log" / "agen.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    if platform.system() == "Windows":
        return layanan_windows(agen)
    if platform.system() == "Darwin":
        pl = Path.home() / "Library" / "LaunchAgents" / "com.kantorai.agen.plist"
        pl.parent.mkdir(parents=True, exist_ok=True)
        pl.write_text(f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
 <key>Label</key><string>com.kantorai.agen</string>
 <key>ProgramArguments</key><array><string>{py}</string><string>{agen}</string></array>
 <key>WorkingDirectory</key><string>{ROOT}</string>
 <key>RunAtLoad</key><true/><key>KeepAlive</key><true/>
 <key>StandardOutPath</key><string>{log}</string><key>StandardErrorPath</key><string>{log}</string>
</dict></plist>
""")
        uid = os.getuid()
        subprocess.run(["launchctl", "bootout", f"gui/{uid}/com.kantorai.agen"], capture_output=True)
        subprocess.run(["launchctl", "bootstrap", f"gui/{uid}", str(pl)], capture_output=True)
        return "launchd (com.kantorai.agen)"
    unit = Path.home() / ".config" / "systemd" / "user" / "kantor-agen.service"
    unit.parent.mkdir(parents=True, exist_ok=True)
    unit.write_text(f"""[Unit]
Description=Kantor AI - penghubung laptop ke server kantor
After=network-online.target

[Service]
WorkingDirectory={ROOT}
ExecStart={py} {agen}
Restart=always
RestartSec=20
StandardOutput=append:{log}
StandardError=append:{log}

[Install]
WantedBy=default.target
""")
    subprocess.run(["systemctl", "--user", "daemon-reload"], capture_output=True)
    subprocess.run(["systemctl", "--user", "enable", "--now", "kantor-agen.service"], capture_output=True)
    subprocess.run(["systemctl", "--user", "restart", "kantor-agen.service"], capture_output=True)
    return "systemd (kantor-agen)"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hub", required=True)
    a = ap.parse_args()
    kode = os.environ.get("KANTOR_HUB_KODE", "")
    if not kode:
        sys.exit("Kode kantor kosong.")
    tulis_env({"KANTOR_HUB_URL": a.hub.rstrip("/"), "KANTOR_HUB_KODE": kode})
    import klien
    import instansi

    print(f"\n{B}1. Token Notion bot{R}  (dari CTO, tidak tampil saat diketik)")
    lama = instansi.muat().get("agen") if instansi.FILE.exists() else None
    slug_lama = lama[0]["slug"] if lama else ""
    tok = baca_env().get(f"NOTION_{slug_lama.upper()}_TOKEN", "") if slug_lama else ""
    perbarui = os.environ.get("KANTOR_PERBARUI") == "1" and bool(tok)
    while True:
        if perbarui:
            print("  (memakai token yang sudah tersimpan)")
        elif tok:
            print("  (memakai token yang sudah tersimpan; ketik baru kalau mau ganti, Enter untuk lanjut)")
            baru = getpass.getpass("  Token Notion: ").strip()
            tok = baru or tok
        else:
            tok = getpass.getpass("  Token Notion: ").strip()
        try:
            prof = klien.panggil("/v1/daftar", {"notion_token": tok})["profil"]
            break
        except klien.HubError as e:
            print(f"  {M}✗ {e}{R}")
            tok, perbarui = "", False
    slug = prof["slug"]
    print(f"  {H}✓ Bot {prof['nama']} milik {prof['owner']['nama']}. Hanya mengerjakan kartu Assigned By "
          f"{prof['assigned_by']['nama']}.{R}")
    d = {"versi": 1, "mode": "laptop",
         "owner": {"nama": prof["owner"]["nama"], "discord_id": prof["owner"].get("discord_id", ""),
                   "notion_person_id": prof["owner"]["notion_person_id"]},
         "agen": [{"slug": slug, "nama": prof["nama"], "runtime": prof.get("runtime") or "claude",
                   "notion_handled_by": prof["notion_handled_by"], "notion_person_id": prof["notion_person_id"],
                   "assigned_by": prof["assigned_by"]}],
         "notion": {"assigned_by": prof["assigned_by"]}}
    instansi.simpan(d)
    tulis_env({f"NOTION_{slug.upper()}_TOKEN": tok})
    import pasang
    pasang.buat_agen(d)
    folder = ROOT / "karyawan" / slug
    cek_aplikasi(d["agen"][0]["runtime"])

    print(f"\n{B}2. Hubungkan ke T3 Code{R}")
    print(f"  a. Buka T3 Code → tambah project → pilih folder:\n     {B}{folder}{R}")
    print("  b. Di project itu, buat webhook pembangun, lalu salin link-nya.")
    lama_wh = baca_env().get(f"T3_WEBHOOK_{slug.upper()}", "")
    wh = lama_wh if perbarui and lama_wh else \
        input(f"  Tempel link webhook{' (Enter = pakai yang lama)' if lama_wh else ''}: ").strip() or lama_wh
    if wh and wh.startswith("https://"):
        tulis_env({f"T3_WEBHOOK_{slug.upper()}": wh})
        klien.panggil("/v1/webhook", {"t3_webhook": wh})
        print(f"  {H}✓ Tersimpan{R}")
    else:
        print(f"  {K}⚠ Belum diisi: {prof['nama']} belum bisa dibangunkan otomatis. Jalankan perintah pasang lagi "
              f"setelah webhook dibuat.{R}")

    cara = pasang_layanan()
    ikon = pintasan_perbarui(a.hub.rstrip("/"))
    try:
        klien.detak({"host": platform.node(), "os": platform.system(), "bot": slug})
        ok = True
    except klien.HubError:
        ok = False
    print(f"\n{H}{B}✅ Selesai.{R} {prof['nama']} siap bekerja di laptop ini.")
    print(f"  Penghubung ke server jalan otomatis ({cara}){'' if ok else ' — tapi server belum terjangkau'}.")
    print("  Biarkan laptop menyala & T3 Code terbuka saat ada tugas. Kalau laptop mati/offline, "
          f"{prof['nama']} akan berkomentar di kartunya dan otomatis lanjut saat online lagi.")
    print("  Memperbarui program: " + (f"klik dua kali ikon \"{Path(ikon).name}\" di Desktop." if ikon
                                       else "jalankan lagi perintah pasang yang sama."))


if __name__ == "__main__":
    main()
