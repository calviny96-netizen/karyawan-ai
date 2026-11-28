#!/usr/bin/env python3
"""MarkasUI LOKAL — pengganti MCP @markasui/mcp, 100% offline (baca salinan di skills/markasui-lokal).

  python3 tools/markas.py daftar [--kategori form]          # = list_components
  python3 tools/markas.py cari tabel                         # = search_components (nama/judul/deskripsi/tag, EN+ID)
  python3 tools/markas.py ambil modal [--fw react] [--ke DIR] [--json]   # = get_component (kode, props, aturan AI, usage)
  python3 tools/markas.py tema [--pm]                        # = get_theme (--pm: versi token PM Kantor AI)
  python3 tools/markas.py setup react                        # = get_setup
  python3 tools/markas.py template [kirana]                  # daftar / detail template dashboard & halaman

Framework: blade, react, vue, svelte, astro, angular. Default react.
Perbarui salinan (butuh internet, opsional): python3 tools/markas.py perbarui
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "skills" / "markasui-lokal"
REG = ROOT / "registry"
FW = ("blade", "react", "vue", "svelte", "astro", "angular")


def index() -> list[dict]:
    return json.loads((REG / "index.json").read_text())


def komponen(nama: str) -> dict:
    f = REG / f"{nama}.json"
    if not f.exists():
        mirip = [i["name"] for i in index() if nama in i["name"]]
        sys.exit(f"komponen '{nama}' tidak ada. Mirip: {', '.join(mirip) or '-'} (lihat: markas.py daftar)")
    return json.loads(f.read_text())


def opt(args, k, d=None):
    return args[args.index(k) + 1] if k in args and args.index(k) + 1 < len(args) else d


def daftar(args):
    kat = opt(args, "--kategori")
    rows = [i for i in index() if not kat or i["category"] == kat]
    for c in sorted({i["category"] for i in rows}):
        print(f"\n## {c}")
        for i in rows:
            if i["category"] == c:
                print(f"- {i['name']}: {i['description']}")
    print(f"\n{len(rows)} komponen")


def cari(args):
    q = " ".join(a for a in args if not a.startswith("--")).lower()
    if not q:
        sys.exit("pakai: markas.py cari <kata>")
    hasil = []
    for i in index():
        d = json.loads((REG / f"{i['name']}.json").read_text())
        teks = " ".join([i["name"], i["title"], i["description"], " ".join(i.get("tags", [])),
                         d.get("i18n", {}).get("id", {}).get("description", ""),
                         d.get("ai", {}).get("whenToUse", "")]).lower()
        skor = sum(teks.count(w) for w in q.split()) + (5 if q in i["name"] else 0)
        if skor:
            hasil.append((skor, i))
    for _, i in sorted(hasil, key=lambda x: -x[0])[:15]:
        print(f"- {i['name']} [{i['category']}]: {i['description']}")
    if not hasil:
        print("tidak ada yang cocok")


def ambil(args):
    nama = args[0]
    fw = opt(args, "--fw", "react")
    if fw not in FW:
        sys.exit(f"framework harus salah satu: {', '.join(FW)}")
    d = komponen(nama)
    f = d["frameworks"].get(fw)
    if not f:
        sys.exit(f"{nama} tidak tersedia untuk {fw}")
    if "--json" in args:
        print(json.dumps({k: v for k, v in d.items() if k != "frameworks"} | {"framework": fw, **f}, ensure_ascii=False, indent=1))
        return
    ke = opt(args, "--ke")
    if ke:
        out = Path(ke) / f["file"]
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(f["code"])
        print(f"disimpan: {out}")
    idn = d.get("i18n", {}).get("id", {})
    print(f"# {d['title']} ({nama}, {fw})\n{idn.get('description') or d['description']}")
    print(f"\nTarget: {f['target']}   Deps: {', '.join(f.get('deps') or []) or '-'}")
    ai = d.get("ai", {})
    print(f"\n## Kapan dipakai\n{ai.get('whenToUse', '-')}\n\n## Aturan AI (WAJIB)")
    for r in ai.get("rules", []):
        print(f"- {r}")
    print("\n## Aksesibilitas")
    for r in d.get("a11y", []):
        print(f"- {r}")
    print("\n## Props")
    for p in d.get("props", []):
        print(f"- {p['name']} ({p['type']}, default {p['default']}): {idn.get('props', {}).get(p['name'], p['description'])}")
    usage = d.get("usage", "")
    m = re.search(rf"## {fw}\b(.*?)(?=\n## |\Z)", usage, re.S | re.I)
    print(f"\n## Contoh pakai\n{(m.group(1) if m else usage).strip()[:2500]}")
    if not ke:
        print(f"\n## Kode ({f['file']})\n{f['code']}")


def tema(args):
    if "--pm" in args:
        print((ROOT / "assets" / "markas-pm.css").read_text())
        return
    d = json.loads((REG / "theme.json").read_text())
    print(d["css"])


def setup(args):
    fw = (args[0] if args else "react").lower()
    t = (ROOT / "docs" / "installation.md").read_text()
    kunci = {"blade": "laravel", "react": "react", "vue": "vue", "svelte": "svelte", "astro": "astro", "angular": "angular"}[fw]
    bagian = re.split(r"\n(?=## )", t)
    pilih = [b for b in bagian if kunci in b.split("\n", 1)[0].lower()] or bagian[:2]
    print("\n".join(pilih))
    print("\nHTML satu file (CRM Page AutoAudit): JANGAN pakai langkah build di atas — pakai skills/dashboard-crm-html/assets/starter.html"
          " + `markas.py tema --pm` (lihat skills/markasui-lokal/SKILL.md).")


def template(args):
    T = ROOT / "templates"
    if not args:
        for d in sorted(p for p in T.iterdir() if p.is_dir()):
            m = json.loads((d / "meta.json").read_text()) if (d / "meta.json").exists() else {}
            print(f"- {d.name}: {m.get('headline', {}).get('id', '')} — komponen: {', '.join(m.get('components', []))}")
        return
    d = T / args[0]
    if not d.exists():
        sys.exit("template tidak ada (lihat: markas.py template)")
    if (d / "README.md").exists():
        print((d / "README.md").read_text())
    print("\nFile lokal:")
    for f in sorted(d.rglob("*")):
        if f.is_file():
            print(f"  {f}")


def perbarui(_args):
    import subprocess
    base = "https://markas.jenderalcorp.com/r"
    subprocess.run(["curl", "-sfL", f"{base}/index.json", "-o", str(REG / "index.json")], check=True)
    subprocess.run(["curl", "-sfL", f"{base}/theme.json", "-o", str(REG / "theme.json")], check=True)
    for i in index():
        subprocess.run(["curl", "-sfL", f"{base}/{i['name']}.json", "-o", str(REG / f"{i['name']}.json")], check=True)
    print(f"diperbarui: {len(index())} komponen. Cek ulang assets/markas-pm.css & uji iframe sebelum dipakai.")


CMD = {"daftar": daftar, "list": daftar, "cari": cari, "search": cari, "ambil": ambil, "get": ambil,
       "tema": tema, "theme": tema, "setup": setup, "template": template, "perbarui": perbarui}

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in CMD:
        print(__doc__)
        sys.exit(1)
    CMD[sys.argv[1]](sys.argv[2:])
