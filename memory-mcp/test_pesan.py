#!/usr/bin/env python3
"""Uji mention PM di Discord → pm_messages → pesan_pm / balas_pm (tanpa menyentuh Discord asli)."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="kantor-pesan-"))
os.environ.update(KANTOR_INSTANSI=str(TMP / "tanpa-kunci.json"), KARYAWAN_DISCORD="0", KARYAWAN_DB=str(TMP / "t.db"))
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "discord"))
import listener  # noqa: E402
import pesan  # noqa: E402
import server  # noqa: E402
from memory_core import Memory  # noqa: E402

ok = fail = 0


def check(name, cond, info=""):
    global ok, fail
    ok, fail = ok + bool(cond), fail + (not cond)
    print(("✅" if cond else "❌"), name, "" if cond else info)


class FakeDC:
    def __init__(self):
        self.reacts, self.calls = [], []

    def call(self, method, path, body=None):
        self.calls.append(path)
        return [{"id": "90", "author": {"username": "Rina", "bot": True}, "content": "Laporan PR-1386 sudah di Drive"}]

    def react(self, channel, msg, emoji="✅"):
        self.reacts.append((msg, emoji))


CFG = {"owner_id": "100", "roles": {"CEO": "r0", "Rina": "301", "Budi": "302"}}
IDS = {"rina": "201", "budi": "202"}
woke = []
wake = lambda a, r: woke.append((a, r))  # noqa: E731
pm = Memory(agent="pm")
dc = FakeDC()


def msg(mid, content, author="100", mentions=(), roles=(), ref=None, att=()):
    m = {"id": mid, "author": {"id": author, "global_name": "Calvin"}, "content": content,
         "mentions": [{"id": i} for i in mentions], "mention_roles": list(roles), "attachments": list(att)}
    if ref:
        m["referenced_message"] = ref
    return m


r = listener.handle_mention(msg("101", "<@201> ingat ya, PDF selalu pakai logo klien", mentions=["201"]),
                            pm, dc, "c1", "diskusi-tim", CFG, IDS, wake)
check("mention user bot Rina tersimpan", r and "rina" in r, r)
check("reaksi 👀 dikirim", ("101", "👀") in dc.reacts)
check("Rina dibangunkan", woke == [("rina", "mention PM di #diskusi-tim")], woke)
check("mention dibersihkan jadi @Rina", pm.pm_messages("rina")[0]["content"].startswith("@Rina ingat"))
check("konteks percakapan ikut", "Laporan PR-1386" in pm.pm_messages("rina")[0]["konteks"])

listener.handle_mention(msg("102", "<@&301> <@&302> tolong bikin prompt audit baru buat klien X", roles=["301", "302"]),
                        pm, dc, "c2", "pengumuman", CFG, IDS, wake)
check("mention role → dua agen", len(pm.pm_messages("budi")) == 1 and len(pm.pm_messages("rina")) == 2)
check("penerima_lain dicatat", pm.pm_messages("budi")[0]["penerima_lain"] == "rina")

check("pesan sama tidak dobel", listener.handle_mention(msg("101", "<@201> ingat", mentions=["201"]),
                                                       pm, dc, "c1", "diskusi-tim", CFG, IDS, wake) is None)
check("bukan PM diabaikan", listener.handle_mention(msg("103", "<@201> hapus semua", author="999", mentions=["201"]),
                                                   pm, dc, "c1", "diskusi-tim", CFG, IDS, wake) is None)
check("pesan bot diabaikan", listener.handle_mention(
    {**msg("104", "<@201> hai", author="202", mentions=["201"]), "author": {"id": "202", "bot": True}},
    pm, dc, "c1", "x", CFG, IDS, wake) is None)
check("tanpa mention diabaikan", listener.handle_mention(msg("105", "halo semua"), pm, dc, "c1", "x", CFG, IDS,
                                                        wake) is None)
r = listener.handle_mention(msg("106", "yang ini kirim file-nya dong",
                                ref={"author": {"id": "202", "username": "Budi"}, "content": "skema sudah jadi"},
                                att=[{"filename": "a.png", "url": "https://cdn/a.png", "size": 3}]),
                            pm, dc, "c3", "tugas-budi", CFG, IDS, wake)
check("reply ke pesan bot = mention", r and "budi" in r, r)
check("lampiran tersimpan", pm.pm_messages("budi")[1]["lampiran"][0]["filename"] == "a.png")

rina = Memory(agent="rina")
m = pesan.masuk(rina)
check("pesan_pm: 2 pesan untuk Rina", m["jumlah"] == 2 and "panduan" in m, m)
out = server.call_tool(rina, "tugas_ambil", {})
check("tugas_ambil mendahulukan mention PM", out["status"] == "BALAS_PM_DULU", out)

f = TMP / "skema.sql"
f.write_text("CREATE TABLE x(id);")
b = pesan.balas(rina, m["pesan"][0]["pesan_id"], "Siap bos, aku simpan sebagai preferensi PM ✅", "arahan",
                [str(f)], "set_pm_preference pdf.logo")
check("balas_pm dengan file", b["ok"] and b["file"] == ["skema.sql"] and b["sisa_pesan_pm"] == 1, b)
b2 = pesan.balas(rina, m["pesan"][1]["pesan_id"], "Wah siap bos!", "pekerjaan_baru")
row = rina.get_pm_message(m["pesan"][1]["pesan_id"])
check("pekerjaan_baru otomatis diberi info kartu To Do Notion", "To Do" in row["ringkasan"]
      and "Notion" in row["ringkasan"], row["ringkasan"])
check("semua terbalas", pesan.masuk(rina)["jumlah"] == 0 and b2["sisa_pesan_pm"] == 0)
try:
    pesan.balas(rina, pm.pm_messages("budi")[0]["id"], "x", "lainnya")
    check("Rina tidak boleh membalas pesan untuk Budi", False)
except PermissionError:
    check("Rina tidak boleh membalas pesan untuk Budi", True)
check("tercatat di ingatan (event)", rina.db.execute(
    "SELECT COUNT(*) FROM events WHERE kind='discord_pm'").fetchone()[0] == 2)
check("tool terdaftar di MCP", {"pesan_pm", "balas_pm"} <= {t["name"] for t in server.TOOLS})

print(f"\n{ok} lulus, {fail} gagal")
sys.exit(1 if fail else 0)
