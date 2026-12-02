#!/usr/bin/env python3
"""Pendengar Discord kantor → ingatan kantor.

1. #tanya-pm — jawaban PM atas pertanyaan Q-<id>:
   • reply (balas) langsung ke pesan pertanyaan bot, ATAU
   • tulis pesan yang diawali "Q-12: jawabannya ..." di #tanya-pm.
2. SEMUA channel kantor — pesan OWNER laptop ini yang me-mention bot miliknya (user bot atau role, termasuk reply
   ke bot) disimpan ke pm_messages, diberi reaksi 👀, lalu agennya dibangunkan untuk memahami & membalas.
3. Bot milik anggota tim lain yang me-mention bot kita → disimpan sebagai "pesan bot" (dari_bot=1): boleh dijawab
   sebatas info, TIDAK PERNAH dieksekusi. Pengaman ping-pong: maks BOT_MAKS pesan per bot per channel / 30 menit.

4. Komentar kartu Notion (Auto Audit Workspace) — tiap 60 detik per bot dengan token bot pribadinya
   (memory-mcp/komentar.py): komentar yang me-mention bot / membalas bot / di kartu milik bot disimpan, lalu
   botnya dibangunkan.

Multi-owner: daftar bot & owner dibaca dari instansi.json (memory-mcp/instansi.py). Perintah hanya dari owner.

Jalan terus (cek tiap 10 detik):   python3 discord/listener.py
Sekali jalan lalu keluar (tes):     python3 discord/listener.py --once

Tanpa dependensi luar (pakai REST API Discord, bukan websocket).
"""

from __future__ import annotations

import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "memory-mcp"))
from memory_core import Memory  # noqa: E402
import instansi  # noqa: E402


def log(*a) -> None:
    """Baris log bercap waktu (dipakai tools/cek_kantor.py untuk memisahkan error baru dari yang lama)."""
    print(time.strftime("[%Y-%m-%d %H:%M:%S]"), *a, flush=True)

API = "https://discord.com/api/v10"
STATE = ROOT / "data" / "listener_state.json"
POLL_SECONDS = 10
KOMENTAR_SECONDS = 60  # comments.list sekali per menit per bot (batas Workspace 60 permintaan/menit/token)
BOT_MAKS = 3          # pesan bot lain → agen kita per channel per 30 menit; lebih dari itu diabaikan (anti ping-pong)
Q_PATTERN = re.compile(r"^\s*\**\s*Q-?(\d+)\s*\**\s*[:.\-–]\s*(.+)", re.S | re.I)


def load_env() -> dict:
    out = {}
    for line in (ROOT / ".env").read_text().splitlines():
        if "=" in line and not line.strip().startswith("#"):
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


class Discord:
    def __init__(self, token: str, others: dict | None = None):
        self.token = token
        self.others = others or {}  # {"budi": token} → balasan dari bot yang tepat

    def for_agent(self, agent: str) -> "Discord":
        tok = self.others.get(agent)
        return Discord(tok) if tok else self

    def call(self, method: str, path: str, body=None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(API + path, data=data, method=method, headers={
            "Authorization": f"Bot {self.token}", "Content-Type": "application/json",
            "User-Agent": "DiscordBot (karyawan-ai, 0.1)"})
        for _ in range(4):
            try:
                with urllib.request.urlopen(req, timeout=20) as r:
                    raw = r.read()
                    return json.loads(raw) if raw else None
            except urllib.error.HTTPError as e:
                if e.code == 429:
                    time.sleep(float(json.loads(e.read()).get("retry_after", 1)) + 0.2)
                    continue
                raise

    def messages_after(self, channel: str, after: str | None):
        q = {"limit": 50}
        if after:
            q["after"] = after
        msgs = self.call("GET", f"/channels/{channel}/messages?{urllib.parse.urlencode(q)}") or []
        return sorted(msgs, key=lambda m: int(m["id"]))  # lama → baru

    def react(self, channel: str, msg: str, emoji: str = "✅"):
        self.call("PUT", f"/channels/{channel}/messages/{msg}/reactions/{urllib.parse.quote(emoji)}/@me")

    def reply(self, channel: str, msg: str, content: str):
        self.call("POST", f"/channels/{channel}/messages", {
            "content": content, "message_reference": {"message_id": msg},
            "allowed_mentions": {"parse": []}})


# Balasan santai ala teman kantor. {nama} = Rina/Budi.
BALASAN_BARU = {
    "rina": [
        "Siap ndan! Rina lanjut kerjain sekarang ya 🙌",
        "Siap bos, makasih arahannya! Langsung Rina gas 💪",
        "Oke noted bos 👌 Rina lanjutin sebentar ya",
        "Siaaap! Makasih udah dijawab, Rina eksekusi dulu 🚀",
        "Noted ndan 🙏 Rina inget ini terus, nggak bakal nanya lagi",
    ],
    "budi": [
        "Siap bos, makasih infonya! Budi lanjut riset ya 🔎",
        "Oke ndan, noted 👍 Budi lanjutin sekarang",
        "Mantap, jelas bos! Budi gas lanjut 🙏",
        "Siap, terima kasih arahannya bos. Budi kerjain dulu ya",
        "Noted 👌 Budi simpen baik-baik, lanjut jalan",
    ],
}
BALASAN_KOREKSI = {
    "rina": ["Oke bos, Rina pakai yang baru ya 👍", "Siap ndan, Rina update ingatannya 🙏"],
    "budi": ["Siap, Budi ganti pakai yang ini ya bos 👍", "Oke noted, Budi update ya 🙏"],
}


def casual_reply(agent: str, corrected: bool, seed: str) -> str:
    pool = (BALASAN_KOREKSI if corrected else BALASAN_BARU).get(agent)
    if not pool:  # bot lain (instalasi tim): pakai pola Rina dengan nama bot ini
        nama = ((instansi.cari(agent) or {}).get("nama") or agent.capitalize())
        pool = [x.replace("Rina", nama) for x in (BALASAN_KOREKSI if corrected else BALASAN_BARU)["rina"]]
    return pool[int(seed) % len(pool)]  # bervariasi per pesan, tapi deterministik


def wake_agent(env: dict, agent: str, reason: str) -> bool:
    """Bangunkan agen lewat webhook T3 (Tahap 3) agar lanjut mengerjakan tugas yang tadi menunggu jawaban."""
    url = instansi.webhook(agent, env)
    if not url:
        return False
    for coba in range(3):  # relay T3 kadang sesaat menjawab 404 hook_not_found → coba lagi
        try:
            req = urllib.request.Request(url, method="POST", data=json.dumps({"agent": agent, "alasan": reason}).encode(),
                                         headers={"Content-Type": "application/json", "User-Agent": "kantor-ai/1"})
            urllib.request.urlopen(req, timeout=20).read()
            return True
        except urllib.error.HTTPError as e:
            if e.code != 404 or coba == 2:
                log("⚠️  webhook", agent, repr(e))
                return False
            time.sleep(8)
        except Exception as e:  # jangan sampai listener mati karena webhook
            log("⚠️  webhook", agent, repr(e))
            return False
    return False


def handle(msg: dict, mem: Memory, dc: Discord, channel: str, bot_ids: set[str], wake=None,
           pm_ids: set[str] | None = None) -> str | None:
    """Proses satu pesan. Mengembalikan deskripsi singkat jika ada jawaban yang disimpan."""
    author = msg.get("author", {})
    if author.get("bot") or author.get("id") in bot_ids:
        return None
    if pm_ids is not None and author.get("id") not in pm_ids:
        return None  # jawaban Q hanya dari owner laptop ini (Q-id milik owner lain bisa bertabrakan)
    content = (msg.get("content") or "").strip()
    if not content:
        return None

    q, answer = None, content
    ref = (msg.get("message_reference") or {}).get("message_id")
    if ref:
        q = mem.question_by_discord_msg(ref)
    if q is None:
        m = Q_PATTERN.match(content)
        if m:
            q, answer = mem.get_question(int(m.group(1))), m.group(2).strip()
    if q is None:
        return None

    who = author.get("global_name") or author.get("username") or "PM"
    if q["status"] == "answered":
        # Jawaban baru untuk pertanyaan yang sudah dijawab = koreksi → simpan versi terbaru.
        note = "diperbarui"
    else:
        note = "tersimpan"
    mem.record_answer(q["id"], answer, answered_by=f"PM ({who}) via Discord")
    dc.react(channel, msg["id"])  # ✅ tetap jadi tanda resmi "sudah tersimpan"
    agent = (q.get("agent") or "rina").lower()
    # Yang membalas adalah bot si penanya (Rina/Budi), bukan selalu Rina.
    replier = dc.for_agent(agent) if hasattr(dc, "for_agent") else dc
    replier.reply(channel, msg["id"], casual_reply(agent, note == "diperbarui", msg["id"]))
    if wake and note == "tersimpan" and q.get("task_ref"):
        wake(agent, f"jawaban Q-{q['id']}")
    return f"Q-{q['id']} {note} ({agent.capitalize()}, tugas {q.get('task_ref') or '-'})"


def mentioned_agents(msg: dict, agent_ids: dict, agent_roles: dict) -> list[str]:
    """Agen yang di-mention: @user bot, @role agen, atau reply ke pesan bot (Discord memasukkannya ke mentions)."""
    users = {u.get("id") for u in msg.get("mentions") or []}
    roles = set(msg.get("mention_roles") or [])
    ref_author = ((msg.get("referenced_message") or {}).get("author") or {}).get("id")
    out = []
    for a in agent_ids:
        if agent_ids.get(a) in users or agent_roles.get(a) in roles or (ref_author and ref_author == agent_ids.get(a)):
            out.append(a)
    return out


def clean_mentions(text: str, names: dict) -> str:
    def sub(m):
        return "@" + names.get(m.group(1), "seseorang")
    return re.sub(r"<@[!&]?(\d+)>", sub, text or "").strip()


def handle_mention(msg: dict, mem: Memory, dc: Discord, channel: str, channel_name: str, cfg: dict,
                   agent_ids: dict, wake=None) -> str | None:
    author = msg.get("author", {})
    if author.get("id") in set(agent_ids.values()):
        return None  # sesama bot milik owner ini (Rina ↔ Budi) diurus lewat ingatan bersama, bukan di sini
    dari_bot = bool(author.get("bot"))
    pm_ids = cfg.get("_pm_ids") or {x for x in (cfg.get("owner_id"), *cfg.get("pm_user_ids", [])) if x}
    if not dari_bot and author.get("id") not in pm_ids:
        return None  # manusia selain owner laptop ini (mis. owner tim lain) tidak bisa memberi arahan
    roles = {k.lower(): v for k, v in cfg.get("roles", {}).items()}
    for ag in instansi.agen():  # role per slug (nama bot bisa beda dengan slug)
        r = cfg.get("roles", {}).get(ag.get("nama", "")) or ag.get("discord_role")
        if r:
            roles[ag["slug"]] = r
    agents = mentioned_agents(msg, agent_ids, roles)
    if not agents:
        return None
    names = {v: k for k, v in cfg.get("roles", {}).items()}
    names.update({agent_ids[a]: a.capitalize() for a in agent_ids if agent_ids[a]})
    who = author.get("global_name") or author.get("username") or "PM"
    if dari_bot:
        who = f"🤖 {who} (bot tim lain)"
    content = clean_mentions(msg.get("content") or "", names)
    lampiran = [{"filename": a.get("filename"), "url": a.get("url"), "content_type": a.get("content_type"),
                 "size": a.get("size")} for a in msg.get("attachments") or []]
    if not content and not lampiran:
        return None
    # Konteks: pesan yang dibalas + beberapa pesan sebelumnya di channel.
    konteks = []
    ref = msg.get("referenced_message")
    if ref:
        ra = (ref.get("author") or {})
        konteks.append(f"[dibalas] {ra.get('global_name') or ra.get('username')}: "
                       f"{clean_mentions(ref.get('content') or '', names)[:800]}")
    try:
        prev = dc.call("GET", f"/channels/{channel}/messages?before={msg['id']}&limit=6") or []
        for p in sorted(prev, key=lambda m: int(m["id"])):
            pa = p.get("author") or {}
            konteks.append(f"{pa.get('global_name') or pa.get('username')}: "
                           f"{clean_mentions(p.get('content') or '', names)[:300]}")
    except Exception:
        pass
    saved, ditahan = [], []
    for a in agents:
        if dari_bot and mem.bot_chat_count(a, channel, author.get("id", "")) >= BOT_MAKS:
            ditahan.append(a)  # pengaman ping-pong antar bot
            continue
        lain = ",".join(x for x in agents if x != a)
        if mem.record_pm_message(a, channel, channel_name, msg["id"], who, content or "(hanya lampiran)",
                                 "\n".join(konteks), lampiran, lain, dari_bot=dari_bot, author_id=author.get("id", "")):
            saved.append(a)
    if ditahan and not saved:
        try:
            dc.react(channel, msg["id"], "⏸️")
        except Exception:
            pass
        return f"pesan bot ditahan (anti ping-pong) #{channel_name} → {', '.join(ditahan)}"
    if not saved:
        return None
    try:
        dc.react(channel, msg["id"], "👀")
    except Exception:
        pass
    for a in saved:
        if wake:
            wake(a, f"{'pesan bot tim lain' if dari_bot else 'mention PM'} di #{channel_name}")
    return f"{'bot' if dari_bot else 'mention'} #{channel_name} → {', '.join(saved)}: {content[:60]}"


def poll_komentar(mem: Memory, env: dict, wake=None) -> list[str]:
    """Satu putaran polling komentar Notion untuk semua bot yang punya token bot pribadi."""
    import komentar
    out = []
    for a in instansi.slugs():
        if not env.get(f"NOTION_{a.upper().replace('-', '_')}_TOKEN"):
            continue
        try:
            baru = komentar.poll(mem, a)
        except Exception as e:  # Workspace mati/502 → checkpoint tidak maju, coba lagi menit berikutnya
            log("⚠️  komentar Notion", a, repr(e)[:300])
            continue
        if baru:
            dari = ", ".join(sorted({b["peran"] for b in baru}))
            out.append(f"komentar Notion → {a}: {len(baru)} baru ({dari})")
            if wake:
                wake(a, f"{len(baru)} komentar Notion baru")
        elif (sisa := komentar.belum_dibalas(mem, a)):  # SETIAP komentar wajib dijawab: bangunkan lagi
            out.append(f"komentar Notion → {a}: {sisa} belum dibalas, dibangunkan lagi")
            if wake:
                wake(a, f"{sisa} komentar Notion belum dibalas")
    return out


def run(once: bool = False):
    env = load_env()
    cfg = json.loads((ROOT / "data" / "discord.json").read_text())
    tanya = cfg["channels"]["tanya-pm"]
    # Semua channel kantor (kecuali log sistem).
    channels = {cid: name for name, cid in cfg["channels"].items() if name not in cfg.get("abaikan_channel", ["log-bot"])}
    slugs = [a for a in instansi.slugs() if instansi.bot_token(a, env)]
    if not slugs:
        raise SystemExit("Belum ada token bot di .env — jalankan ~pasang-kantor.command dulu.")
    dc = Discord(instansi.bot_token(slugs[0], env), others={a: instansi.bot_token(a, env) for a in slugs[1:]})
    agent_ids = {a: instansi.app_id(a, env) for a in slugs}
    bot_ids = set(agent_ids.values())
    pm_ids = instansi.owner_ids() or {cfg.get("owner_id")}
    cfg["_pm_ids"] = pm_ids
    for a in instansi.agen():  # role agen dari instansi (instalasi tim) melengkapi discord.json
        if a.get("discord_role"):
            cfg.setdefault("roles", {}).setdefault(a["nama"], a["discord_role"])
    mem = Memory(agent="pm")
    wake = lambda a, r: wake_agent(env, a, r)  # noqa: E731

    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    last = state.get("channels") or {}
    if "last_id" in state and tanya not in last:  # migrasi format lama (hanya #tanya-pm)
        last[tanya] = state["last_id"]
    for cid, name in channels.items():
        if cid not in last:  # channel baru: mulai dari sekarang, jangan proses riwayat lama
            latest = dc.messages_after(cid, None)
            last[cid] = latest[-1]["id"] if latest else "0"
            log(f"▶️  mulai mendengarkan #{name} dari pesan", last[cid])
    STATE.write_text(json.dumps({"channels": last}))
    log(f"🟢 listener menyala, memantau {len(channels)} channel + komentar Notion")
    terakhir_komentar = 0.0

    while True:
        if time.time() - terakhir_komentar >= KOMENTAR_SECONDS:
            terakhir_komentar = time.time()
            for d in poll_komentar(mem, load_env(), wake=wake):
                log("💬", d)
        for cid, name in channels.items():
            try:
                for m in dc.messages_after(cid, last[cid]):
                    done = handle(m, mem, dc, cid, bot_ids, wake=wake, pm_ids=pm_ids) if cid == tanya else None
                    if not done:
                        done = handle_mention(m, mem, dc, cid, name, cfg, agent_ids, wake=wake)
                    if done:
                        log("💾", done)
                    last[cid] = m["id"]
                    STATE.write_text(json.dumps({"channels": last}))
            except Exception as e:  # jaringan putus dsb. → coba lagi nanti
                log("⚠️ ", name, repr(e))
        if once:
            return
        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    run(once="--once" in sys.argv)
