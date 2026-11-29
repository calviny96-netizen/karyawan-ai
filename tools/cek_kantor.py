#!/usr/bin/env python3
"""Cek kesehatan Kantor AI (server Linux atau Mac). Hanya MEMBACA, tidak mengubah apa pun dan tidak membangunkan bot.

  python3 tools/cek_kantor.py

Yang dicek: konfigurasi & rahasia, ingatan kantor, MCP agen, tes otomatis, n8n, listener Discord, token bot Discord,
Notion, Google Drive, Claude Code / Codex / T3 Code, sleep server, dan sisa disk/RAM.
"""
from __future__ import annotations

import json
import os
import platform
import shutil
import sqlite3
import subprocess
import sys
import time
import calendar
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "memory-mcp"))
LINUX = platform.system() == "Linux"
hasil = {"ok": 0, "peringatan": 0, "gagal": 0}


def lapor(status: str, teks: str) -> None:
    ikon = {"ok": "✅", "peringatan": "⚠️ ", "gagal": "❌"}[status]
    hasil[status] += 1
    print(f"  {ikon} {teks}")


def sh(*cmd, timeout=30) -> tuple[int, str]:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode, (r.stdout + r.stderr).strip()
    except FileNotFoundError:
        return 127, "tidak ditemukan"
    except subprocess.TimeoutExpired:
        return 124, "waktu habis"


def bagian(judul: str):
    def bungkus(fn):
        def jalan():
            print(f"\n{judul}")
            try:
                fn()
            except Exception as e:  # satu cek gagal tidak boleh menghentikan cek lain
                lapor("gagal", f"Pengecekan berhenti karena error: {type(e).__name__}: {str(e)[:160]}")
        return jalan
    return bungkus


def http_get(url: str, headers: dict | None = None, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": "KantorAI-cek (+local)", **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read()


@bagian("1. Konfigurasi")
def cek_konfigurasi():
    import instansi
    env = ROOT / ".env"
    if not env.exists():
        lapor("gagal", ".env tidak ada, jadi semua token hilang. Pulihkan dari backup.")
    else:
        mode = oct(env.stat().st_mode & 0o777)
        lapor("ok" if mode == "0o600" else "peringatan",
              ".env ada dan terkunci." if mode == "0o600" else f".env bisa dibaca user lain ({mode}). Jalankan: chmod 600 .env")
    d = instansi.muat()
    agen = d["agen"]
    lapor("ok", f"Owner {d['owner'].get('nama')} dengan {len(agen)} bot: {', '.join(a['nama'] for a in agen)}.")
    ab = (d.get("notion") or {}).get("assigned_by")
    lapor("ok" if ab else "peringatan", f"Kunci Notion aktif: hanya kartu dari {ab.get('nama')}." if ab
          else "Kunci Assigned By belum diisi, bot bisa mengambil kartu dari siapa saja.")
    e = instansi.env()
    kurang = [k for a in agen for k in (f"{a['slug'].upper()}_BOT_TOKEN", f"T3_WEBHOOK_{a['slug'].upper()}")
              if not e.get(k)] + [k for k in ["NOTION_N8N_TOKEN", *(f"NOTION_{a['slug'].upper()}_TOKEN" for a in agen)]
                                  if not e.get(k)]
    lapor("ok" if not kurang else "gagal", "Semua token dan webhook terisi." if not kurang
          else f"Masih kosong di .env: {', '.join(kurang)}")


@bagian("2. Ingatan kantor & MCP agen")
def cek_ingatan():
    db = ROOT / "data" / "office.db"
    if not db.exists():
        lapor("gagal", "data/office.db tidak ada, ingatan kantor hilang.")
        return
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    utuh = c.execute("PRAGMA quick_check").fetchone()[0]
    hitung = {t: c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("decisions", "lessons", "tasks", "questions")}
    c.close()
    lapor("ok" if utuh == "ok" else "gagal", "Database ingatan utuh." if utuh == "ok" else f"Database ingatan rusak: {utuh}")
    lapor("ok", f"Isinya {hitung['decisions']} keputusan, {hitung['lessons']} pelajaran, {hitung['tasks']} tugas, "
                f"{hitung['questions']} pertanyaan ke PM.")
    import instansi
    for a in instansi.agen():
        msg = (json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05",
               "capabilities": {}, "clientInfo": {"name": "cek", "version": "1"}}}) + "\n" +
               json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}) + "\n")
        try:
            r = subprocess.run([sys.executable, str(ROOT / "memory-mcp" / "server.py")], input=msg, capture_output=True,
                               text=True, timeout=20, env={**os.environ, "AGENT_NAME": a["slug"], "KARYAWAN_DISCORD": "0"})
            alat = [t["name"] for ln in r.stdout.splitlines() if '"id": 2' in ln or '"id":2' in ln
                    for t in json.loads(ln).get("result", {}).get("tools", [])]
        except Exception as e:
            alat, r = [], type("x", (), {"stderr": str(e)})
        lapor("ok" if "tugas_ambil" in alat else "gagal", f"MCP {a['nama']} menyala dengan {len(alat)} tool."
              if alat else f"MCP {a['nama']} gagal menyala: {(r.stderr or '')[-160:]}")


@bagian("3. Tes otomatis")
def cek_tes():
    for t in ("test_gaya", "test_multiowner", "test_kantor", "test_pesan", "test_scenario", "test_komentar",
              "../hub/test_hub"):
        kode, out = sh(sys.executable, str(ROOT / "memory-mcp" / f"{t}.py"), timeout=300)
        t = t.rsplit("/", 1)[-1]
        akhir = out.splitlines()[-1] if out else ""
        lapor("ok" if kode == 0 else "gagal", f"{t}: {akhir}" if kode == 0 else f"{t} gagal: {akhir[:160]}")


@bagian("4. n8n (antrean Notion)")
def cek_n8n():
    import instansi
    port = instansi.env().get("KANTOR_N8N_PORT") or "5678"
    docker = ["sudo", "-n", "docker"] if LINUX and sh("docker", "ps")[0] != 0 else ["docker"]
    kode, out = sh(*docker, "inspect", "-f", "{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{end}}", "kantor-n8n")
    if kode != 0:
        lapor("gagal", "Container kantor-n8n tidak ada atau Docker tidak bisa diakses. Kalau baru setup, logout lalu login dulu "
              "(supaya grup docker aktif), lalu: sudo docker compose up -d")
        return
    lapor("ok" if out.startswith("running") else "gagal", f"Container n8n {'jalan' if out.startswith('running') else 'mati'} ({out}).")
    try:
        kode_http, body = http_get(f"http://127.0.0.1:{port}/healthz", timeout=5)
        lapor("ok", f"n8n menjawab di http://localhost:{port}.")
    except Exception as e:
        lapor("gagal", f"n8n tidak menjawab di port {port}: {e}")
    kode, out = sh(*docker, "exec", "kantor-n8n", "n8n", "list:workflow", "--active=true", timeout=60)
    aktif = [ln.split("|", 1)[-1] for ln in out.splitlines() if "|" in ln]
    lapor("ok" if aktif else "peringatan", f"Workflow aktif: {', '.join(aktif)}." if aktif
          else "Belum ada workflow aktif, jadi kartu Notion baru tidak akan membangunkan bot. Aktifkan di n8n.")
    kode, out = sh(*docker, "exec", "kantor-n8n", "printenv", "KANTOR_AGEN_JSON")
    lapor("ok" if kode == 0 and out else "peringatan", "Daftar bot sudah terbaca oleh n8n." if kode == 0 and out
          else "n8n belum membaca data/n8n.env. Jalankan: python3 tools/n8n_kantor.py lalu docker compose up -d")


@bagian("5. Listener Discord")
def cek_listener():
    if LINUX:
        kode, out = sh("systemctl", "--user", "is-active", "kantor-listener")
        lapor("ok" if out == "active" else "gagal", "Listener jalan sebagai layanan (otomatis nyala lagi kalau mati)."
              if out == "active" else f"Listener tidak jalan ({out}). Coba: systemctl --user restart kantor-listener")
    else:
        pid = ROOT / "data" / "listener.pid"
        hidup = pid.exists() and sh("kill", "-0", pid.read_text().strip())[0] == 0
        lapor("ok" if hidup else "gagal", "Listener jalan." if hidup else "Listener mati. Jalankan ~nyalakan-kantor.command")
    log = ROOT / "data" / "log" / "listener.log"
    if log.exists():
        import re
        import time as _t
        batas = _t.strftime("[%Y-%m-%d %H:%M:%S]", _t.localtime(_t.time() - 30 * 60))
        baris = log.read_text(errors="ignore").splitlines()[-500:]
        baru = [b for b in baris if re.match(r"\[\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\]", b) and b[:21] >= batas]
        galat = [b for b in baru if "⚠️" in b or "Error" in b or "Traceback" in b]
        if not baru:
            lapor("ok", "Belum ada catatan baru di log 30 menit terakhir (error lama dari Mac diabaikan).")
        elif len(galat) * 2 > len(baru):
            lapor("peringatan", f"{len(galat)} dari {len(baru)} catatan 30 menit terakhir berupa error, contohnya: {galat[-1][22:140]}")
        else:
            lapor("ok", f"Log 30 menit terakhir normal ({len(galat)} error sementara dari {len(baru)} catatan).")


@bagian("6. Bot Discord, Notion, Google Drive")
def cek_layanan():
    import instansi
    e = instansi.env()
    for a in instansi.agen():
        tok = instansi.bot_token(a["slug"], e)
        try:
            _, body = http_get("https://discord.com/api/v10/users/@me", {"Authorization": f"Bot {tok}"})
            lapor("ok", f"Token bot {a['nama']} valid (masuk sebagai {json.loads(body).get('username')}).")
        except Exception as x:
            lapor("gagal", f"Token bot {a['nama']} ditolak Discord: {x}")
    import kantor
    for a in instansi.agen():
        try:
            q = kantor.antrean(a["slug"])
            lapor("ok", f"Notion {a['nama']}: {len(q['in_progress'])} sedang jalan, {len(q['to_do_urut_prioritas'])} To Do.")
        except Exception as x:
            lapor("gagal", f"Notion untuk {a['nama']} gagal dibaca: {str(x)[:160]}")
            continue
        try:  # komentar butuh token bot pribadi
            kantor.Notion(a["slug"]).rpc("users.list", {})
        except Exception as x:
            lapor("gagal", f"Token Notion {a['nama']} bukan token bot pribadi, komentar & status tidak bisa: {str(x)[:120]}")
            continue
        db = ROOT / "data" / "office.db"
        try:
            c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
            r = c.execute("SELECT diperbarui_at FROM notion_checkpoint WHERE agent=?", (a["slug"],)).fetchone()
            baru = c.execute("SELECT count(*) FROM notion_komentar WHERE agent=? AND status='baru'", (a["slug"],)).fetchone()[0]
            c.close()
        except sqlite3.Error:
            r, baru = None, 0
        if not r:
            lapor("peringatan", f"Komentar Notion {a['nama']} belum pernah dipolling. Restart listener: "
                                "systemctl --user restart kantor-listener")
        else:
            menit = (time.time() - calendar.timegm(time.strptime(r[0], "%Y-%m-%d %H:%M:%S"))) / 60
            lapor("ok" if menit < 5 else "gagal",
                  f"Komentar Notion {a['nama']} dipantau (terakhir {menit:.0f} menit lalu"
                  + (f", {baru} belum ditangani)." if baru else ").") if menit < 5
                  else f"Polling komentar Notion {a['nama']} berhenti {menit:.0f} menit. Cek data/log/listener.log")
    if not shutil.which("rclone"):
        lapor("gagal", "rclone belum terpasang, upload hasil ke Drive tidak bisa.")
    else:
        kode, out = sh("rclone", "lsf", "gdrive:", "--max-depth", "1", "--dirs-only", timeout=40)
        lapor("ok" if kode == 0 else "gagal", "Google Drive tersambung." if kode == 0
              else f"Google Drive belum tersambung ({out[-120:]}). Jalankan: rclone config reconnect gdrive:")


@bagian("6b. Hub untuk bot di laptop karyawan")
def cek_hub():
    data = ROOT / "data" / "hub.json"
    if not data.exists():
        lapor("ok", "Belum ada bot laptop (Hub tidak dipakai).")
        return
    kode, _ = sh("systemctl", "--user", "is-active", "kantor-hub") if LINUX else (1, "")
    lapor("ok" if kode == 0 else "gagal", "Hub jalan sebagai layanan." if kode == 0
          else "Hub tidak jalan. Jalankan: systemctl --user restart kantor-hub")
    d = json.loads(data.read_text())
    lapor("ok" if d.get("url_publik") else "peringatan", f"Alamat Hub: {d['url_publik']}." if d.get("url_publik")
          else "Alamat publik Hub belum diatur, laptop karyawan belum bisa terhubung. Lihat hub/README.md.")
    for slug, b in d.get("bot", {}).items():
        if b.get("dicabut"):
            continue
        if not (b.get("notion_token") and b.get("t3_webhook")):
            lapor("peringatan", f"{b['nama']} (laptop {b['owner']['nama']}) belum dipasang di laptop.")
            continue
        menit = (time.time() - float(b.get("detak_at") or 0)) / 60
        lapor("ok" if menit < 5 else "peringatan", f"{b['nama']} di laptop {b['owner']['nama']} online."
              if menit < 5 else f"{b['nama']} offline {menit:.0f} menit (laptop {b['owner']['nama']} mati/tanpa internet). "
                                "Kartu barunya otomatis dikomentari.")


@bagian("7. Mesin agen")
def cek_mesin():
    for nama, cmd in (("Claude Code", "claude"), ("Codex", "codex")):
        kode, out = sh(cmd, "--version")
        lapor("ok" if kode == 0 else "gagal", f"{nama} {out.splitlines()[0] if out else ''}" if kode == 0
              else f"{nama} belum terpasang.")
    cred = Path.home() / ".claude" / ".credentials.json"
    if LINUX:
        lapor("ok" if cred.exists() else "gagal", "Claude Code sudah login." if cred.exists()
              else "Claude Code belum login. Jalankan claude lalu /login")
    kode, out = sh("codex", "login", "status")
    lapor("ok" if kode == 0 else "gagal", "Codex sudah login." if kode == 0 else "Codex belum login. Jalankan: codex login")
    t3 = shutil.which("t3code") or Path("/opt/T3 Code").exists() or Path("/Applications/T3 Code (Beta).app").exists() \
        or sh("dpkg", "-s", "t3-code")[0] == 0
    lapor("ok" if t3 else "peringatan", "T3 Code terpasang." if t3 else "T3 Code belum terdeteksi.")
    kode, out = sh("pgrep", "-fi", "t3.code|t3code")
    lapor("ok" if kode == 0 else "peringatan", "T3 Code sedang terbuka." if kode == 0
          else "T3 Code belum dibuka. Bot hanya bisa dibangunkan kalau T3 Code menyala.")


@bagian("8. Server")
def cek_server():
    if LINUX:
        kode, out = sh("systemctl", "is-enabled", "sleep.target")
        lapor("ok" if out == "masked" else "peringatan", "Sleep dimatikan, server tetap jalan." if out == "masked"
              else "Server masih bisa sleep. Jalankan lagi langkah 7 di ~setup-server.sh")
        mem = dict(ln.split(":", 1) for ln in Path("/proc/meminfo").read_text().splitlines() if ":" in ln)
        luang = int(mem["MemAvailable"].split()[0]) / 1024 ** 2
        total = int(mem["MemTotal"].split()[0]) / 1024 ** 2
        lapor("ok" if luang >= 2 else "peringatan", f"RAM luang {luang:.1f} dari {total:.0f} GB.")
    du = shutil.disk_usage(ROOT)
    lapor("ok" if du.free > 10 * 1024 ** 3 else "peringatan", f"Disk luang {du.free / 1024 ** 3:.0f} GB.")


if __name__ == "__main__":
    print(f"🩺 Cek kesehatan Kantor AI di {platform.node()} ({ROOT})")
    for cek in (cek_konfigurasi, cek_ingatan, cek_tes, cek_n8n, cek_listener, cek_layanan, cek_hub, cek_mesin,
                cek_server):
        cek()
    print(f"\nHasil: {hasil['ok']} beres, {hasil['peringatan']} perlu dilihat, {hasil['gagal']} bermasalah.")
    if not hasil["gagal"]:
        print("Kantor sehat. Pastikan kantor di Mac sudah mati supaya bot tidak membalas dua kali.")
    sys.exit(1 if hasil["gagal"] else 0)
