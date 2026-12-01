#!/usr/bin/env python3
"""Pemasang Kantor AI untuk satu laptop (satu owner, 1–5 bot). Dijalankan oleh ~pasang-kantor.command.

  python3 tools/pasang.py                 # wizard lengkap
  python3 tools/pasang.py --cek           # hanya deteksi hardware & prasyarat
  python3 tools/pasang.py --ulang-agen    # buat ulang folder & SOP agen dari instansi.json (setelah pull-github)

Urutan wizard: hardware → prasyarat → Discord user ID → jumlah bot (maks 5) → nama tiap bot + token (link portal
Discord muncul per bot) → username Notion pemberi tugas (Assigned By) → token Notion → tulis config.
Rahasia hanya ditulis ke .env (chmod 600). Tidak ada yang dikirim ke luar selain cek token ke Discord/Notion.
"""
from __future__ import annotations

import getpass
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(os.environ.get("KANTOR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "memory-mcp"))
os.environ.setdefault("KANTOR_INSTANSI", str(ROOT / "instansi.json"))
import instansi  # noqa: E402

OFFLINE = os.environ.get("KANTOR_PASANG_OFFLINE") == "1"   # untuk uji: lewati cek token ke internet
KEBUTUHAN_RAM = {1: "1–2 GB", 2: "2–4 GB", 3: "4–6 GB", 4: "6–8 GB", 5: "8 GB"}
BUTUH_GB = {1: 2, 2: 4, 3: 6, 4: 7, 5: 8}
PORTAL = "https://discord.com/developers/applications"
# Izin bot: lihat channel, kirim pesan & thread, lampiran, reaksi, baca riwayat, kelola channel & role (untuk gabung.py)
IZIN = (1 << 10) | (1 << 11) | (1 << 14) | (1 << 15) | (1 << 16) | (1 << 6) | (1 << 4) | (1 << 28) | (1 << 35) | (1 << 38)
B, H, K, M, R = "\033[1m", "\033[32m", "\033[33m", "\033[31m", "\033[0m"


# ───────────────────────────── utilitas ─────────────────────────────
def sh(*cmd: str) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=20).stdout.strip()
    except Exception:
        return ""


def tanya(label: str, valid=None, contoh: str = "", default: str = "", rahasia: bool = False) -> str:
    while True:
        teks = f"{label}{f' (contoh: {contoh})' if contoh else ''}{f' [{default}]' if default else ''}: "
        v = (getpass.getpass(teks) if rahasia and sys.stdin.isatty() else input(teks)).strip() or default
        if not valid:
            return v
        err = valid(v)
        if not err:
            return v
        print(f"  {M}✗ {err}{R}")


def judul(t: str) -> None:
    print(f"\n{B}━━ {t} ━━{R}")


def http_json(url: str, headers: dict, body: dict | None = None) -> dict:
    req = urllib.request.Request(url, headers={**headers, "Content-Type": "application/json",
                                                "User-Agent": "DiscordBot (karyawan-ai, 0.2)"},
                                 data=json.dumps(body).encode() if body is not None else None,
                                 method="POST" if body is not None else "GET")
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read())


# ───────────────────────────── 1. hardware ─────────────────────────────
def hardware() -> dict:
    hw = {"os": f"macOS {sh('sw_vers', '-productVersion')}" if platform.system() == "Darwin" else platform.platform()}
    prof = sh("system_profiler", "SPHardwareDataType")
    get = lambda k: (re.search(rf"{k}:\s*(.+)", prof) or [None, ""])[1].strip()  # noqa: E731
    hw["model"] = get("Model Name") or sh("sysctl", "-n", "hw.model") or platform.machine()
    hw["chip"] = get("Chip") or sh("sysctl", "-n", "machdep.cpu.brand_string") or platform.processor()
    hw["cpu_core"] = int(sh("sysctl", "-n", "hw.ncpu") or os.cpu_count() or 0)
    mem = sh("sysctl", "-n", "hw.memsize")
    hw["ram_gb"] = round(int(mem) / 1024 ** 3) if mem.isdigit() else 0
    vm = sh("vm_stat")
    page = int((re.search(r"page size of (\d+)", vm) or [0, 16384])[1])
    pages = sum(int((re.search(rf"{k}:\s+(\d+)", vm) or [0, 0])[1]) for k in ("Pages free", "Pages inactive", "Pages speculative"))
    hw["ram_luang_gb"] = round(pages * page / 1024 ** 3, 1)
    du = shutil.disk_usage(str(Path.home()))
    hw["disk_luang_gb"] = round(du.free / 1024 ** 3)
    sisa = max(hw["ram_gb"] * 0.5, hw["ram_gb"] - 8)
    hw["rekomendasi_bot"] = max([n for n, g in BUTUH_GB.items() if g <= sisa] or [1])
    return hw


def tampil_hardware(hw: dict) -> None:
    judul("1. Perangkat kamu")
    print(f"  Model     : {hw['model']}  ({hw['chip']}, {hw['cpu_core']} core)")
    print(f"  Sistem    : {hw['os']}")
    print(f"  RAM       : {hw['ram_gb']} GB  (sedang luang ±{hw['ram_luang_gb']} GB)")
    print(f"  Disk luang: {hw['disk_luang_gb']} GB")
    print("\n  Kebutuhan RAM bot (di luar macOS & aplikasi lain, termasuk Docker + n8n):")
    for n, g in KEBUTUHAN_RAM.items():
        tanda = f"  {H}← rekomendasi maks untuk laptop ini{R}" if n == hw["rekomendasi_bot"] else ""
        print(f"    {n} bot : {g}{tanda}")
    if hw["disk_luang_gb"] and hw["disk_luang_gb"] < 15:
        print(f"  {K}⚠ Disk luang < 15 GB — Docker/n8n & hasil kerja butuh ruang.{R}")


# ───────────────────────────── 2. prasyarat ─────────────────────────────
PRASYARAT = [  # (nama, cek, cara pasang, perintah otomatis)
    ("Homebrew", "brew", "https://brew.sh", None),
    ("Python 3", "python3", "brew install python", ["brew", "install", "python"]),
    ("Node.js", "node", "brew install node", ["brew", "install", "node"]),
    ("Git", "git", "brew install git", ["brew", "install", "git"]),
    ("Colima", "colima", "brew install colima", ["brew", "install", "colima"]),
    ("Docker CLI", "docker", "brew install docker docker-compose", ["brew", "install", "docker", "docker-compose"]),
    ("rclone (Google Drive)", "rclone", "brew install rclone", ["brew", "install", "rclone"]),
    ("Claude Code", "claude", "npm i -g @anthropic-ai/claude-code", ["npm", "i", "-g", "@anthropic-ai/claude-code"]),
    ("Codex CLI", "codex", "npm i -g @openai/codex", ["npm", "i", "-g", "@openai/codex"]),
]


def t3_ada() -> bool:
    return any(Path("/Applications").glob("T3 Code*.app")) or any((Path.home() / "Applications").glob("T3 Code*.app"))


def prasyarat(interaktif: bool = True) -> list[str]:
    judul("2. Aplikasi yang dibutuhkan")
    kurang = []
    for nama, cmd, cara, _ in PRASYARAT:
        ada = shutil.which(cmd) is not None
        print(f"  {'✅' if ada else '❌'} {nama:<22} {'' if ada else '→ ' + cara}")
        if not ada:
            kurang.append(nama)
    ada_t3 = t3_ada()
    print(f"  {'✅' if ada_t3 else '❌'} {'T3 Code':<22} {'' if ada_t3 else '→ pasang aplikasi T3 Code (minta installer ke admin)'}")
    if not ada_t3:
        kurang.append("T3 Code")
    bisa = [p for p in PRASYARAT if p[0] in kurang and p[3] and shutil.which(p[3][0])]
    if interaktif and bisa and tanya(f"\n  Pasang otomatis {', '.join(p[0] for p in bisa)} sekarang? (y/n)", default="y").lower() == "y":
        for nama, _, _, cmd in bisa:
            print(f"  ⏳ {nama}…")
            subprocess.run(cmd)
        return prasyarat(interaktif=False)
    return kurang


# ───────────────────────────── 3–5. Discord ─────────────────────────────
def v_discord_id(v: str) -> str | None:
    return None if re.fullmatch(r"\d{17,20}", v) else "Discord ID berupa 17–20 angka"


def cek_token_bot(token: str, app_id: str) -> str | None:
    if OFFLINE:
        return None
    try:
        me = http_json("https://discord.com/api/v10/users/@me", {"Authorization": f"Bot {token}"})
    except urllib.error.HTTPError as e:
        return f"token ditolak Discord ({e.code}) — salin ulang dari tab Bot → Reset Token"
    except Exception as e:
        return f"tidak bisa menghubungi Discord: {e}"
    if me.get("id") != app_id:
        return f"token ini milik bot lain ({me.get('username')}), bukan Application ID {app_id}"
    print(f"  {H}✓ Token valid: bot @{me.get('username')}{R}")
    return None


def langkah_bot(i: int, sudah: list[str]) -> dict:
    judul(f"Bot #{i}")
    nama = tanya(f"  Beri nama untuk Bot #{i}", contoh="Sari", valid=lambda v: (
        "nama 2–20 huruf/angka" if not re.fullmatch(r"[A-Za-z][A-Za-z0-9 ]{1,19}", v) else
        "nama sudah dipakai bot lain di laptop ini" if instansi.slugify(v) in sudah else None))
    slug = instansi.slugify(nama)
    rt = tanya("  Mesin bot ini: 1 = Claude Code, 2 = Codex", default="1" if i % 2 else "2",
               valid=lambda v: None if v in ("1", "2") else "pilih 1 atau 2")
    print(f"""
  {B}Buat bot Discord "{nama}":{R}
   1. Buka {B}{PORTAL}{R} → New Application → nama: {nama}
   2. Tab {B}General Information{R} → salin {B}Application ID{R}
   3. Tab {B}Bot{R} → Reset Token → salin token, lalu nyalakan {B}MESSAGE CONTENT INTENT{R} → Save""")
    if sys.platform == "darwin" and sys.stdin.isatty():
        sh("open", PORTAL)
    app = tanya("  Application ID", valid=v_discord_id)
    while True:
        tok = tanya("  Bot token (tidak tampil saat diketik)", rahasia=True,
                    valid=lambda v: None if len(v) > 50 and v.count(".") == 2 else "format token bot tidak dikenali")
        err = cek_token_bot(tok, app)
        if not err:
            break
        print(f"  {M}✗ {err}{R}")
    undang = f"https://discord.com/oauth2/authorize?client_id={app}&scope=bot&permissions={IZIN}"
    print(f"  🔗 Link undangan ke server kantor (kirim ke admin server bila kamu bukan admin):\n     {undang}")
    return {"slug": slug, "nama": nama, "runtime": "claude" if rt == "1" else "codex",
            "_app_id": app, "_token": tok, "undangan": undang}


# ───────────────────────────── 6–7. Notion ─────────────────────────────
def kantor_cfg() -> dict:
    return json.loads((ROOT / "kantor.json").read_text())


def cek_notion(token: str, username: str, bots: list[dict]) -> tuple[dict | None, str | None]:
    """→ (assigned_by, error). Juga mengisi identitas Handled By tiap bot bila user Notion-nya sudah ada."""
    if OFFLINE:
        return {"nama": username.capitalize(), "username": username.lower(), "person_id": ""}, None
    cfg = kantor_cfg()["notion"]
    try:
        r = http_json(f"{cfg['base_url'].rstrip('/')}/api/rpc/databases.schema", {"Authorization": f"Bearer {token}"},
                      {"database": cfg["database"]})["data"]
    except urllib.error.HTTPError as e:
        return None, f"token Notion ditolak ({e.code}) — minta token baru ke CTO"
    except Exception as e:
        return None, f"tidak bisa menghubungi Notion: {e}"
    props = r.get("properties") or []
    opsi = lambda nama: next((p.get("options") or [] for p in props if p.get("name") == nama), [])  # noqa: E731
    u = username.strip().lower()
    orang = next((o for o in opsi("Assigned By") if u in (str(o.get("username", "")).lower(), str(o.get("name", "")).lower())), None)
    lama = next((o for o in opsi("Assigned By (Notion)") if str(o.get("name", "")).lower() == u), None)
    if not (orang or lama):
        nama2 = sorted({o.get("username") or o.get("name") for o in opsi("Assigned By")} |
                       {o.get("name") for o in opsi("Assigned By (Notion)")} - {None})
        return None, f"'{username}' tidak ditemukan di kolom Assigned By. Pilihan: {', '.join(nama2)}"
    for b in bots:
        hb = next((o for o in opsi("Handled By") if b["slug"] in (str(o.get("username", "")).lower(),)
                   or str(o.get("name", "")).lower().startswith(b["nama"].lower() + "-")), None)
        if hb:
            b["notion_handled_by"], b["notion_person_id"] = hb.get("name", ""), hb.get("id", "")
    return {"nama": (orang or lama).get("name"), "username": (orang or {}).get("username") or u,
            "person_id": (orang or {}).get("id", "")}, None


def cek_token_bot(token: str) -> str | None:
    """Token bot pribadi bisa memanggil users.list (token tim/baca biasa ditolak 403)."""
    if OFFLINE:
        return None
    cfg = kantor_cfg()["notion"]
    try:
        http_json(f"{cfg['base_url'].rstrip('/')}/api/rpc/users.list", {"Authorization": f"Bearer {token}"}, {})
        return None
    except urllib.error.HTTPError as e:
        return ("ini bukan token bot pribadi (403) — minta CTO menerbitkan Token bot pribadi untuk bot ini"
                if e.code == 403 else f"token ditolak ({e.code})")
    except Exception as e:
        return f"tidak bisa menghubungi Notion: {e}"


# ───────────────────────────── 8. tulis config ─────────────────────────────
def tulis_env(nilai: dict) -> None:
    p = ROOT / ".env"
    baris = p.read_text().splitlines() if p.exists() else ["# RAHASIA — jangan dibagikan / di-commit."]
    ada = {l.split("=", 1)[0].strip(): i for i, l in enumerate(baris) if "=" in l and not l.lstrip().startswith("#")}
    for k, v in nilai.items():
        if not v and k in ada:
            continue  # nilai kosong tidak menimpa yang sudah diisi
        if k in ada:
            baris[ada[k]] = f"{k}={v}"
        else:
            baris.append(f"{k}={v}")
    p.write_text("\n".join(baris) + "\n")
    os.chmod(p, 0o600)


def isi_templat(teks: str, ganti: dict) -> str:
    for k, v in ganti.items():
        teks = teks.replace("{{" + k + "}}", v)
    return teks


def python_windows(teks: str) -> str:
    """Di Windows perintah `python3` sering tidak ada: pakai interpreter yang menjalankan pemasang ini."""
    if os.name != "nt":
        return teks
    exe = Path(sys.executable).as_posix()
    return (teks.replace('python3 \\"', '\\"' + exe + '\\" \\"').replace("'python3 \"", "'\"" + exe + "\" \"")
            .replace('"python3"', json.dumps(exe)))


ATURAN_LAMA = ("   Status **Done** hanya dipindah PM — jangan pernah mencoba.",
               "   Done, Hold, lanjut, dan revisi hanya atas keputusan owner: lihat **Aturan Kartu & Keputusan PM** (dikunci).")


def kunci_aturan(sop: Path) -> bool:
    """Pasang/segarkan semua blok bersama/aturan-*.md di SOP bot (dikunci, sama untuk semua bot). True kalau berubah."""
    if not sop.exists():
        return False
    teks = asli = sop.read_text().replace(*ATURAN_LAMA)
    for sumber in sorted((ROOT / "bersama").glob("aturan-*.md")):
        nama = sumber.stem
        mulai = f"<!-- KUNCI:{nama} (dari bersama/{sumber.name}, jangan diedit di sini) -->"
        akhir = f"<!-- /KUNCI:{nama} -->"
        blok = f"{mulai}\n{sumber.read_text().strip()}\n{akhir}"
        if f"<!-- KUNCI:{nama} " in teks and akhir in teks:
            i, j = teks.index(f"<!-- KUNCI:{nama} "), teks.index(akhir) + len(akhir)
            teks = teks[:i] + blok + teks[j:]
        elif "\n## Gaya bicara" in teks:
            teks = teks.replace("\n## Gaya bicara", f"\n{blok}\n\n## Gaya bicara", 1)
        else:
            teks = teks.rstrip() + "\n\n" + blok + "\n"
    if teks != sop.read_text():
        sop.write_text(teks)
        return True
    return False


def blok_laptop(sop: Path, g: dict) -> bool:
    """Bot di laptop karyawan: sisipkan/segarkan blok MODE LAPTOP (tanpa Discord) tepat di bawah judul SOP."""
    mulai, akhir = "<!-- KUNCI:mode-laptop -->", "<!-- /KUNCI:mode-laptop -->"
    blok = f"{mulai}\n{isi_templat((ROOT / 'templat' / 'agen' / 'MODE-LAPTOP.md').read_text().strip(), g)}\n{akhir}"
    teks = sop.read_text()
    if mulai in teks and akhir in teks:
        baru = teks[:teks.index(mulai)] + blok + teks[teks.index(akhir) + len(akhir):]
    else:
        baris = teks.split("\n", 1)
        baru = baris[0] + "\n\n" + blok + "\n" + (baris[1] if len(baris) > 1 else "")
    if baru != teks:
        sop.write_text(baru)
        return True
    return False


def izinkan_tool_codex(cfg: Path) -> list[str]:
    """Codex minta izin per tool MCP: pastikan SEMUA tool ingatan kantor (termasuk tool baru dari pull-github)
    berstatus approve, supaya bot tidak macet menunggu persetujuan."""
    import server  # memory-mcp/server.py
    teks = cfg.read_text()
    kurang = [t["name"] for t in server.TOOLS if f"[mcp_servers.memory.tools.{t['name']}]" not in teks]
    if kurang:
        cfg.write_text(teks.rstrip() + "\n" + "".join(f"[mcp_servers.memory.tools.{n}]\napproval_mode = \"approve\"\n"
                                                      for n in kurang))
    return kurang


def buat_agen(d: dict) -> list[str]:
    """Folder karyawan/<slug> + SOP + config MCP untuk tiap bot. File SOP yang sudah ada TIDAK ditimpa."""
    T = ROOT / "templat" / "agen"
    owner, agen = d["owner"].get("nama", "PM"), d["agen"]
    ab = (d.get("notion") or {}).get("assigned_by") or {}
    cfg = kantor_cfg()["notion"]
    kanban = f"[kanban]({cfg['base_url'].rstrip('/')}/d/{cfg['database']})"
    hasil = []
    for i, a in enumerate(agen):
        rekan = [x["nama"] for x in agen if x["slug"] != a["slug"]]
        g = {"NAMA": a["nama"], "SLUG": a["slug"], "SLUG_BESAR": a["slug"].upper(), "OWNER": owner, "ROOT": ROOT.as_posix(),
             "PERAN": a.get("peran") or "prompt engineer & analis", "PERAN_JUDUL": a.get("peran_judul") or "Prompt Engineer",
             "REKAN": (f"Rekan kerjamu: {', '.join('**' + r + '**' for r in rekan)} (ingatan kantor dipakai bersama)."
                       if rekan else ""),
             "AGEN_PERTAMA": agen[0]["nama"], "KANBAN": kanban, "ASSIGNED_BY": ab.get("nama") or "(belum dikunci)"}
        folder = ROOT / "karyawan" / a["slug"]
        (folder / "workspace").mkdir(parents=True, exist_ok=True)
        sop = folder / ("CLAUDE.md" if a["runtime"] == "claude" else "AGENTS.md")
        if not sop.exists():
            sop.write_text(isi_templat((T / "SOP.md").read_text(), g))
            hasil.append(str(sop.relative_to(ROOT)))
        if d.get("mode") == "laptop" and blok_laptop(sop, g):
            hasil.append(f"{sop.relative_to(ROOT)} (mode laptop)")
        if kunci_aturan(sop):  # selalu, juga untuk SOP lama: bersama/aturan-*.md dikunci untuk semua bot
            hasil.append(f"{sop.relative_to(ROOT)} (aturan bersama diperbarui)")
        if a["runtime"] == "claude":
            (folder / ".claude").mkdir(exist_ok=True)
            for src, dst in (("mcp.json", folder / ".mcp.json"), ("claude-settings.json", folder / ".claude" / "settings.json")):
                if not dst.exists():
                    dst.write_text(python_windows(isi_templat((T / src).read_text(), g)))
        else:
            (folder / ".codex").mkdir(exist_ok=True)
            dst = folder / ".codex" / "config.toml"
            if not dst.exists():
                dst.write_text(python_windows(isi_templat((T / "codex-config.toml").read_text(), g)))
            izinkan_tool_codex(dst)
        if i == next((j for j, x in enumerate(agen) if x["runtime"] == "claude"), -1) and not (folder / "KONSOLIDASI.md").exists():
            (folder / "KONSOLIDASI.md").write_text(isi_templat((T / "KONSOLIDASI.md").read_text(), g))
    import skillset
    skillset.tautkan_semua()
    return hasil


def tulis_discord_json(d: dict) -> None:
    """data/discord.json = server bersama (dari repo) + owner laptop ini. Yang sudah ada tidak ditimpa."""
    p = ROOT / "data" / "discord.json"
    p.parent.mkdir(exist_ok=True)
    if p.exists():
        return
    bersama = json.loads((ROOT / "bersama" / "discord-server.json").read_text())
    bersama["owner_id"] = d["owner"]["discord_id"]
    p.write_text(json.dumps(bersama, indent=1))


# ───────────────────────────── alur utama ─────────────────────────────
def wizard() -> None:
    print(f"{B}🏢 Pemasang Kantor AI{R} — satu laptop = satu owner, maksimal {instansi.MAKS_AGEN} bot.")
    hw = hardware()
    tampil_hardware(hw)
    kurang = prasyarat()
    if kurang:
        print(f"\n  {K}Masih kurang: {', '.join(kurang)}. Wizard tetap bisa lanjut; pasang sisanya sebelum menyalakan kantor.{R}")

    judul("3. Owner (kamu)")
    print("  Discord → Settings → Advanced → Developer Mode ON → klik kanan nama kamu → Copy User ID")
    nama_owner = tanya("  Nama kamu", contoh="Devina", valid=lambda v: None if v else "wajib diisi")
    discord_id = tanya("  Discord user ID", contoh="1575552477451911205", valid=v_discord_id)

    judul("4. Jumlah bot")
    for n, g in KEBUTUHAN_RAM.items():
        print(f"    {n} bot butuh RAM {g}")
    print(f"  Laptop ini ({hw['ram_gb']} GB) disarankan maksimal {B}{hw['rekomendasi_bot']} bot{R}.")
    jumlah = int(tanya(f"  Mau buat berapa bot? (1–{instansi.MAKS_AGEN})", default=str(min(2, hw["rekomendasi_bot"])),
                       valid=lambda v: None if v.isdigit() and 1 <= int(v) <= instansi.MAKS_AGEN
                       else f"isi angka 1–{instansi.MAKS_AGEN} (maksimal {instansi.MAKS_AGEN} bot per laptop)"))
    if jumlah > hw["rekomendasi_bot"]:
        print(f"  {K}⚠ {jumlah} bot melebihi rekomendasi untuk RAM {hw['ram_gb']} GB — laptop bisa lambat.{R}")

    bots = []
    for i in range(1, jumlah + 1):
        bots.append(langkah_bot(i, [b["slug"] for b in bots]))

    judul("5. Notion")
    username = tanya("  Username Notion pemberi tugas (bot HANYA mengerjakan kartu yang Assigned By orang ini)",
                     contoh="devina", valid=lambda v: None if v else "wajib diisi")
    while True:
        token = tanya("  Token Notion 'Baca tugas' untuk n8n (dari CTO, tidak tampil saat diketik)", rahasia=True,
                      valid=lambda v: None if len(v) > 10 else "token terlalu pendek")
        ab, err = cek_notion(token, username, bots)
        if not err:
            break
        print(f"  {M}✗ {err}{R}")
        if "tidak ditemukan" in err:
            username = tanya("  Username Notion pemberi tugas", valid=lambda v: None if v else "wajib diisi")
    print(f"  {H}✓ Dikunci: hanya kartu Assigned By {ab['nama']}{R}")
    print("  Setiap bot memakai TOKEN BOT PRIBADI sendiri (CTO: Pengaturan → Token layanan → Token bot pribadi,\n"
          "  izin ubah aktif). Komentar & perubahan status tercatat atas nama bot itu.")
    for b in bots:
        while True:
            t = tanya(f"  Token bot pribadi Notion untuk {b['nama']}", rahasia=True,
                      valid=lambda v: None if len(v) > 10 else "token terlalu pendek")
            err = cek_token_bot(t)
            if not err:
                b["_notion_token"] = t
                break
            print(f"  {M}✗ {err}{R}")

    d = {"versi": 1, "owner": {"nama": nama_owner, "discord_id": discord_id},
         "agen": [{k: v for k, v in b.items() if not k.startswith("_") and k != "undangan"} for b in bots],
         "notion": {"assigned_by": ab}, "hardware": {k: hw[k] for k in ("model", "chip", "ram_gb")}}
    instansi.simpan(d)
    env = {"NOTION_N8N_TOKEN": token}
    for b in bots:
        env[f"NOTION_{b['slug'].upper()}_TOKEN"] = b.get("_notion_token", "")
        env[f"{b['slug'].upper()}_APP_ID"] = b["_app_id"]
        env[f"{b['slug'].upper()}_BOT_TOKEN"] = b["_token"]
        env.setdefault(f"T3_WEBHOOK_{b['slug'].upper()}", "")
    tulis_env(env)
    tulis_discord_json(d)
    dibuat = buat_agen(d)

    judul("✅ Selesai — langkah berikutnya")
    tanpa_notion = [b["nama"] for b in d["agen"] if not b.get("notion_person_id")]
    print(f"  Config: instansi.json · rahasia: .env (chmod 600) · SOP: {', '.join(dibuat) or '-'}")
    print("  1. Pastikan tiap bot sudah diundang ke server kantor (link di atas), lalu jalankan:\n"
          "       python3 discord/gabung.py        # buat role & channel tugas-<bot> milikmu")
    if tanpa_notion:
        print(f"  2. {K}Minta CTO menambahkan user Notion untuk: {', '.join(n + '-Karyawan AI' for n in tanpa_notion)}"
              f" (kolom Handled By), lalu jalankan: python3 tools/pasang.py --notion{R}")
    print("  3. Buka T3 Code → tambah project folder karyawan/<bot> untuk tiap bot, buat webhook pembangun,\n"
          "     isi T3_WEBHOOK_<BOT> di .env, lalu jalankan python3 tools/n8n_kantor.py")
    print("  4. Google Drive (tempat hasil kerja): `rclone config` → remote bernama gdrive (login akun Google kantor),\n"
          "     lalu isi \"drive_folder\" (ID folder Drive) tiap bot di instansi.json.")
    print("  5. Klik dua kali ~nyalakan-kantor.command.   Update dari tim: ~pull-github.command")


def perbarui_notion() -> None:
    d = instansi.muat()
    e = instansi.env()
    tok = e.get("NOTION_N8N_TOKEN") or next((e.get(f"NOTION_{a['slug'].upper()}_TOKEN") for a in d["agen"]
                                             if e.get(f"NOTION_{a['slug'].upper()}_TOKEN")), "")
    ab, err = cek_notion(tok, (d.get("notion", {}).get("assigned_by") or {}).get("username", ""), d["agen"])
    if err:
        sys.exit(err)
    d["notion"]["assigned_by"] = ab
    instansi.simpan(d)
    print("✓ Identitas Notion diperbarui:", [(a["nama"], a.get("notion_handled_by") or "BELUM ADA") for a in d["agen"]])


if __name__ == "__main__":
    a = sys.argv[1:]
    try:
        if "--cek" in a:
            tampil_hardware(hardware())
            prasyarat(interaktif=False)
        elif "--ulang-agen" in a:
            print("dibuat:", buat_agen(instansi.muat()) or "(semua sudah ada)")
        elif "--notion" in a:
            perbarui_notion()
        else:
            wizard()
    except (KeyboardInterrupt, EOFError):
        print("\nDibatalkan — belum ada yang diubah kecuali yang sudah tercetak di atas.")
