#!/usr/bin/env python3
"""Penjaga sebelum push ke GitHub: tolak commit bila ada rahasia di file yang akan dikirim.

  python3 tools/cek_rahasia.py            # periksa file yang di-stage (git diff --cached)
  python3 tools/cek_rahasia.py --semua    # periksa semua file yang dilacak git

Memeriksa: (1) nilai apa pun dari .env (token bot, Notion, webhook, GitHub) yang muncul di file,
(2) pola token umum, (3) file terlarang (.env, instansi.json, data/, Bearer Token).
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
POLA = [
    (r"[MNO][A-Za-z\d_-]{23,27}\.[A-Za-z\d_-]{6}\.[A-Za-z\d_-]{27,}", "token bot Discord"),
    (r"\b(ntn|secret)_[A-Za-z0-9]{30,}", "token Notion"),
    (r"\bgh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,}", "token GitHub"),
    (r"\bsk-(ant-)?[A-Za-z0-9_-]{30,}", "API key"),
    (r"\bAKIA[0-9A-Z]{16}\b", "AWS key"),
    (r"-----BEGIN [A-Z ]*PRIVATE KEY-----", "private key"),
]
TERLARANG = re.compile(r"(^|/)\.env($|\.)|^instansi\.json$|^data/|Bearer Token|\.pem$|rclone\.conf$")


def env_values() -> list[str]:
    p = ROOT / ".env"
    out = []
    if p.exists():
        for line in p.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                v = v.strip().strip("'\"")
                # Hanya kunci rahasia (ID server/aplikasi Discord bukan rahasia)
                if len(v) >= 12 and re.search(r"TOKEN|SECRET|WEBHOOK|KEY|PASS|PAT\b", k.upper()):
                    out.append(v)
    return out


def main() -> int:
    semua = "--semua" in sys.argv
    cmd = ["git", "-C", str(ROOT), "ls-files"] if semua else ["git", "-C", str(ROOT), "diff", "--cached", "--name-only", "--diff-filter=ACMR"]
    files = [f for f in subprocess.run(cmd, capture_output=True, text=True).stdout.splitlines() if f]
    rahasia = env_values()
    temuan = []
    for f in files:
        if TERLARANG.search(f):
            temuan.append((f, "file terlarang"))
            continue
        p = ROOT / f
        if not p.is_file() or p.stat().st_size > 5_000_000:
            continue
        try:
            teks = p.read_text(errors="ignore")
        except Exception:
            continue
        for v in rahasia:
            if v in teks:
                temuan.append((f, "berisi nilai dari .env"))
                break
        for rx, nama in POLA:
            if re.search(rx, teks):
                temuan.append((f, nama))
    if temuan:
        print("❌ DITOLAK — ada rahasia yang akan terkirim:")
        for f, s in temuan:
            print(f"   {f}: {s}")
        return 1
    print(f"✅ Aman: {len(files)} file diperiksa, tidak ada rahasia.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
