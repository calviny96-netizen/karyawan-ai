#!/usr/bin/env python3
"""MCP server (stdio, JSON-RPC 2.0) untuk Memori Kantor AI.

Tanpa dependensi luar. Jalankan oleh Claude Code / Codex lewat konfigurasi MCP:
    python3 server.py        (env AGENT_NAME=rina, opsional KARYAWAN_DB=/path/office.db)
"""

from __future__ import annotations

import base64
import json
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from memory_core import Memory, dumps  # noqa: E402
import kantor  # noqa: E402
import perpustakaan  # noqa: E402
import skillset  # noqa: E402
import pesan  # noqa: E402
import gaya_chat  # noqa: E402
import komentar  # noqa: E402

SERVER_INFO = {"name": "karyawan-memory", "version": "0.1.0"}

S = lambda **props: {"type": "object", "properties": props}  # noqa: E731
STR = {"type": "string"}

TOOLS = [
    {
        "name": "start_task",
        "description": "WAJIB dipanggil di awal setiap tugas. Mendaftarkan tugas dan mengembalikan "
                       "ingatan terkait: tugas mirip yang pernah dikerjakan, jawaban PM, keputusan, "
                       "pelajaran, dan preferensi PM.",
        "inputSchema": {**S(task_ref={**STR, "description": "ID tugas, mis. ID kartu Notion 'NT-14'"},
                             title=STR, description=STR), "required": ["task_ref", "title"]},
    },
    {
        "name": "ask_pm",
        "description": "SATU-SATUNYA cara bertanya ke Project Manager. Otomatis mencari apakah "
                       "pertanyaan serupa sudah pernah dijawab. Jika sudah, jawaban lama dikembalikan "
                       "dan kamu TIDAK boleh bertanya lagi.",
        "inputSchema": {**S(question=STR, task_ref=STR,
                             context={**STR, "description": "Kenapa butuh jawaban ini"},
                             force={"type": "boolean", "description": "true hanya jika jawaban lama tidak berlaku"},
                             reason={**STR, "description": "Wajib jika force=true: apa bedanya dengan kasus lama"}),
                        "required": ["question"]},
    },
    {
        "name": "record_answer",
        "description": "Simpan jawaban PM untuk pertanyaan Q-<id>. WAJIB dipanggil segera setelah PM menjawab.",
        "inputSchema": {**S(question_id={"type": "integer"}, answer=STR, answered_by=STR),
                        "required": ["question_id", "answer"]},
    },
    {
        "name": "record_decision",
        "description": "Simpan keputusan teknis/aturan yang berlaku ke depan (mis. 'semua tanggal ISO 8601'). "
                       "Isi supersedes_id jika keputusan ini menggantikan keputusan lama.",
        "inputSchema": {**S(topic=STR, decision=STR, rationale=STR, task_ref=STR, decided_by=STR,
                             supersedes_id={"type": "integer"}), "required": ["topic", "decision"]},
    },
    {
        "name": "record_lesson",
        "description": "Simpan pelajaran dari kesalahan/feedback agar tidak terulang.",
        "inputSchema": {**S(lesson=STR, task_ref=STR), "required": ["lesson"]},
    },
    {
        "name": "set_pm_preference",
        "description": "Simpan/ubah preferensi kerja PM (mis. key='ukuran_pr', value='kecil, < 300 baris').",
        "inputSchema": {**S(key=STR, value=STR, source=STR), "required": ["key", "value"]},
    },
    {
        "name": "log_event",
        "description": "Catat kejadian penting selama tugas (progres, hambatan, temuan).",
        "inputSchema": {**S(content=STR, task_ref=STR, kind=STR), "required": ["content"]},
    },
    {
        "name": "recall",
        "description": "Cari di seluruh ingatan kantor (tugas, jawaban PM, keputusan, pelajaran, catatan).",
        "inputSchema": {**S(query=STR, kinds={"type": "array", "items": {
            "type": "string", "enum": ["task", "question", "decision", "lesson", "event", "asset"]}},
            limit={"type": "integer"}), "required": ["query"]},
    },
    {
        "name": "daily_digest",
        "description": "Khusus konsolidasi malam: semua tugas, tanya-jawab, keputusan, pelajaran, dan catatan "
                       "dalam N jam terakhir, plus semua keputusan aktif dan tugas yang menggantung.",
        "inputSchema": S(since_hours={"type": "integer", "description": "Default 24"}),
    },
    {
        "name": "finish_task",
        "description": "WAJIB dipanggil saat tugas selesai/terblokir: ringkasan, file yang diubah, commit/PR.",
        "inputSchema": {**S(task_ref=STR, summary=STR, files=STR, commits=STR,
                             outcome={**STR, "description": "done | blocked | cancelled"}),
                        "required": ["task_ref", "summary"]},
    },
    # ── Tahap 4: aset berkelanjutan (per klien, berversi) ──
    {
        "name": "simpan_aset",
        "description": "WAJIB setelah membuat/mengubah aset yang akan dipakai lagi (skema SQLite, database, prompt, "
                       "template/laporan PDF, workflow n8n, script). Disalin ke perpustakaan/<klien>/<nama>/vN, "
                       "di-commit git, dan didaftarkan ke ingatan agar tugas lanjutan menemukannya dari kata kunci.",
        "inputSchema": {**S(nama={**STR, "description": "Nama tetap aset, mis. 'db-chat-wa' atau 'prompt-audit-sales'"},
                             jenis={**STR, "enum": list(perpustakaan.JENIS)},
                             files={"type": "array", "items": STR, "description": "Path absolut file/folder"},
                             klien={**STR, "description": "Nama perusahaan klien (sama persis tiap kali)"},
                             deskripsi=STR,
                             kata_kunci={**STR, "description": "Kata kunci pencarian: nama klien, divisi, topik"},
                             task_ref=STR, link={**STR, "description": "Link Drive/AutoAudit (opsional)"}),
                        "required": ["nama", "jenis", "files", "klien"]},
    },
    {
        "name": "daftar_aset",
        "description": "Lihat aset aktif (versi terbaru) per klien, atau cari aset dengan kata kunci.",
        "inputSchema": S(klien=STR, query=STR),
    },
    {
        "name": "simpan_skill",
        "description": "Buat/perbarui SKILL (prosedur kerja yang bisa dipakai ulang) di skills/<nama>/SKILL.md — langsung "
                       "dipakai bersama Rina & Budi. Pakai saat PM mengajarkan CARA mengerjakan sesuatu (langkah, format, "
                       "checklist) atau kamu menemukan prosedur yang berhasil dan akan berulang. Aturan/fakta singkat → "
                       "record_decision; preferensi PM → set_pm_preference (bukan skill).",
        "inputSchema": {**S(nama={**STR, "description": "kebab-case, mis. 'laporan-bulanan-klinik'"},
                             deskripsi={**STR, "description": "APA isinya + KAPAN dipakai (kata kunci pemicu)"},
                             isi={**STR, "description": "Markdown: tujuan, langkah, format output, contoh, jangan"},
                             alasan={**STR, "description": "Kenapa dibuat/diubah, mis. 'arahan PM di PR-12'"},
                             task_ref=STR, arahan_pm={"type": "boolean", "description": "true jika atas arahan PM"}),
                        "required": ["nama", "deskripsi", "isi", "alasan"]},
    },
    {
        "name": "daftar_skill",
        "description": "Lihat semua skill bersama kantor (nama + kapan dipakai).",
        "inputSchema": S(),
    },
    # ── Mention PM di Discord (semua channel kantor) ──
    {
        "name": "pesan_pm",
        "description": "Daftar mention PM di Discord yang belum kamu balas (isi, konteks percakapan, lampiran). "
                       "Cek ini SETIAP kali dibangunkan, sebelum mengambil tugas Notion.",
        "inputSchema": S(),
    },
    {
        "name": "balas_pm",
        "description": "Balas mention PM di thread Discord yang sama (sebagai bot-mu), boleh melampirkan file, lalu "
                       "tandai selesai. jenis: pertanyaan | arahan | skill | minta_file | pekerjaan_baru | "
                       "klarifikasi | lainnya. pekerjaan_baru = permintaan kerja baru (prompt, continuous, SQL, "
                       "database, laporan, dll.) → JANGAN dikerjakan; balasan otomatis diberi info wajib kartu To Do "
                       "Notion.",
        "inputSchema": {**S(pesan_id={"type": "integer"},
                             isi={**STR, "description": "Balasan santai, maks ~1900 karakter"},
                             jenis={**STR, "enum": list(pesan.JENIS)},
                             files={"type": "array", "items": STR, "description": "Path absolut file (≤10 MB/file)"},
                             ringkasan={**STR, "description": "Apa yang kamu lakukan/simpan, untuk ingatan"}),
                        "required": ["pesan_id", "isi", "jenis"]},
    },
    # ── Tahap 3: antrean tugas Notion + Google Drive ──
    {
        "name": "tugas_antrean",
        "description": "Lihat antrean tugasmu di Notion (In Progress + To Do, sudah diurutkan prioritas High dulu).",
        "inputSchema": S(),
    },
    {
        "name": "tugas_ambil",
        "description": "Ambil & mulai tugas Notion. Tanpa record_id = otomatis yang In Progress, lalu To Do "
                       "prioritas tertinggi. Mengubah status → In Progress, membuat folder Drive bernama ID tugas, "
                       "mengisi Link Hasil, memanggil start_task, dan mengembalikan brief lengkap.",
        "inputSchema": S(record_id={**STR, "description": "UUID record (opsional)"}),
    },
    {
        "name": "tugas_konteks",
        "description": "Baca field, notes lengkap, riwayat komentar, dan daftar gambar pada kartu milikmu.",
        "inputSchema": {**S(record_id=STR), "required": ["record_id"]},
    },
    {
        "name": "kartu_gambar",
        "description": "Baca gambar Workspace sebagai gambar visual. Pakai nama dari notes.images atau images/gambar "
                       "di komentar. Untuk lampiran komentar, sertakan komentar_id. Untuk gambar notes, kosongkan komentar_id.",
        "inputSchema": {**S(record_id=STR, nama=STR, komentar_id=STR), "required": ["record_id", "nama"]},
    },
    {
        "name": "tugas_kumpulkan",
        "description": "Kumpulkan hasil: upload file/folder ke folder Drive tugas, isi Link Hasil + Ringkasan Agen, "
                       "status → Review, finish_task, lapor ke Discord #laporan.",
        "inputSchema": {**S(record_id=STR, files={"type": "array", "items": STR,
                                                   "description": "Path absolut file/folder hasil"},
                             ringkasan={**STR, "description": "Teks atau hingga 5 poin '- ...'"}),
                        "required": ["record_id", "files", "ringkasan"]},
    },
    {
        "name": "tugas_putuskan",
        "description": "Jalankan keputusan OWNER atas kartu Notion: done (PM bilang oke/setuju), hold (PM minta tunda), "
                       "lanjut (PM minta lanjutkan kartu Hold), revisi (PM memberi feedback/koreksi). WAJIB dipakai "
                       "bila owner memutuskan begitu, dan HANYA atas pesan owner (pesan_id dari pesan_pm). Jangan "
                       "pernah memindah ke Done atas inisiatif sendiri. Bukti perintah owner (permalink Discord / ID komentar) "
                       "otomatis dikirim ke Workspace.",
        "inputSchema": {**S(record_id=STR, keputusan={"type": "string", "enum": ["done", "hold", "lanjut", "revisi"]},
                             pesan_id={"type": "integer", "description": "ID pesan Discord owner (dari pesan_pm)"},
                             komentar_id={**STR, "description": "ATAU ID komentar owner di kartu (dari komentar_masuk)"},
                             catatan=STR),
                        "required": ["record_id", "keputusan"]},
    },
    {
        "name": "tugas_buat",
        "description": "Buat kartu To Do BARU untuk DIRIMU SENDIRI saat diminta membantu / tugas dioper dari kartu lain "
                       "lewat komentar. Hanya atas komentar OWNER-mu (komentar_id dari komentar_masuk). Peminta bukan "
                       "owner → hasilnya PERLU_IZIN_OWNER: balas 'siap', mention owner minta izin, tunggu 'ya', lalu "
                       "panggil lagi dengan komentar_id balasan owner. Tidak bisa membuat kartu untuk bot lain.",
        "inputSchema": {**S(komentar_id={**STR, "description": "ID komentar owner yang meminta / mengizinkan"},
                             judul={**STR, "description": "Judul kartu (Prompt Name), singkat & jelas"},
                             brief={**STR, "description": "Brief lengkap: apa yang dikerjakan, sumber data, hasil yang diharapkan"},
                             prioritas=STR, tenggat={**STR, "description": "YYYY-MM-DD (opsional)"}),
                        "required": ["komentar_id", "judul", "brief"]},
    },
    {
        "name": "tugas_butuh_info",
        "description": "Pertanyaan yang MEMBLOKIR tugas Notion: lewat ask_pm (tidak tanya ulang) + komentar di kartu "
                       "yang me-mention owner. Status kartu tidak diubah (Hold hanya atas perintah owner). Balasan "
                       "owner di Discord atau di thread komentar otomatis tercatat. Untuk pertanyaan tidak memblokir, "
                       "pakai ask_pm biasa.",
        "inputSchema": {**S(record_id=STR, question=STR, context=STR, force={"type": "boolean"}, reason=STR),
                        "required": ["record_id", "question"]},
    },
    # ── Komentar kartu Notion (polling tiap menit oleh listener) ──
    {
        "name": "komentar_masuk",
        "description": "Komentar Notion untukmu yang belum ditangani: yang me-mention kamu, membalas komentarmu, atau "
                       "ada di kartu milikmu. Cek SETIAP kali dibangunkan, bersama pesan_pm.",
        "inputSchema": S(),
    },
    {
        "name": "komentar_balas",
        "description": "Balas komentar Notion di thread yang sama (parentId otomatis), atas nama bot-mu. Aturan "
                       "komunikasi berlaku. mention = nama/username yang perlu dipanggil (opsional).",
        "inputSchema": {**S(komentar_id=STR, isi=STR, mention={"type": "array", "items": STR}),
                        "required": ["komentar_id", "isi"]},
    },
    {
        "name": "komentar_kirim",
        "description": "Tulis komentar baru di kartu milikmu, misalnya untuk memanggil rekan atau owner. mention = "
                       "daftar nama/username Workspace (mis. ['Rina','Devina']), otomatis jadi @[user:<uuid>] dan "
                       "penerima dapat notifikasi.",
        "inputSchema": {**S(record_id=STR, isi=STR, mention={"type": "array", "items": STR}),
                        "required": ["record_id", "isi"]},
    },
    {
        "name": "komentar_tandai",
        "description": "Tandai komentar Notion sudah dibaca tanpa dibalas (mis. ucapan terima kasih, basa-basi bot).",
        "inputSchema": {**S(komentar_id=STR), "required": ["komentar_id"]},
    },
]


# Pesan chat yang dikirim bot → dicek gaya_chat dulu (aturan komunikasi DIKUNCI, bersama/aturan-komunikasi.md)
GAYA_DIJAGA = {"balas_pm": "isi", "ask_pm": "question", "tugas_butuh_info": "question", "tugas_kumpulkan": "ringkasan",
               "komentar_balas": "isi", "komentar_kirim": "isi"}


# Proses kartu yang gagal → bot berkomentar di kartu & me-mention owner (bahasa sederhana).
TAHAP = {"tugas_ambil": "dimulai", "tugas_kumpulkan": "dikirim", "tugas_butuh_info": "ditanyakan",
         "tugas_putuskan": "dipindah"}


def call_tool(mem: Memory, name: str, args: dict):
    if name in GAYA_DIJAGA:
        ditolak = gaya_chat.tolak(args.get(GAYA_DIJAGA[name]) or "", GAYA_DIJAGA[name])
        if ditolak:
            return ditolak
    try:
        return _call_tool(mem, name, args)
    except Exception as e:
        if name in TAHAP and args.get("record_id"):
            kantor.kabar_gagal(mem, mem.agent, args["record_id"], TAHAP[name], e)
        raise


def _call_tool(mem: Memory, name: str, args: dict):
    if name == "start_task":
        return mem.start_task(args["task_ref"], args["title"], args.get("description", ""))
    if name == "ask_pm":
        return mem.ask_pm(args["question"], args.get("task_ref", ""), args.get("context", ""),
                          bool(args.get("force", False)), args.get("reason", ""))
    if name == "record_answer":
        return mem.record_answer(int(args["question_id"]), args["answer"], args.get("answered_by", "PM"))
    if name == "record_decision":
        return mem.record_decision(args["topic"], args["decision"], args.get("rationale", ""),
                                   args.get("task_ref", ""), args.get("decided_by", "PM"),
                                   args.get("supersedes_id"))
    if name == "record_lesson":
        return mem.record_lesson(args["lesson"], args.get("task_ref", ""))
    if name == "set_pm_preference":
        return mem.set_pm_preference(args["key"], args["value"], args.get("source", ""))
    if name == "log_event":
        return mem.log_event(args["content"], args.get("task_ref", ""), args.get("kind", "note"))
    if name == "recall":
        return mem.recall(args["query"], args.get("kinds"), int(args.get("limit", 8)))
    if name == "daily_digest":
        return mem.daily_digest(int(args.get("since_hours", 24)))
    if name == "finish_task":
        return mem.finish_task(args["task_ref"], args["summary"], args.get("files", ""),
                               args.get("commits", ""), args.get("outcome", "done"))
    if name == "simpan_aset":
        return perpustakaan.simpan(mem, args["nama"], args.get("jenis", "lainnya"), list(args.get("files") or []),
                                   args.get("klien", ""), args.get("deskripsi", ""), args.get("kata_kunci", ""),
                                   args.get("task_ref", ""), args.get("link", ""))
    if name == "daftar_aset":
        return perpustakaan.daftar(mem, args.get("klien", ""), args.get("query", ""))
    if name == "simpan_skill":
        return skillset.simpan(mem, args["nama"], args["deskripsi"], args["isi"], args.get("alasan", ""),
                               args.get("task_ref", ""), bool(args.get("arahan_pm", False)))
    if name == "daftar_skill":
        return skillset.daftar()
    if name == "pesan_pm":
        return pesan.masuk(mem)
    if name == "balas_pm":
        return pesan.balas(mem, int(args["pesan_id"]), args.get("isi", ""), args.get("jenis", "lainnya"),
                           list(args.get("files") or []), args.get("ringkasan", ""))
    if name == "tugas_antrean":
        out = kantor.antrean(mem.agent)
        pm = pesan.masuk(mem)
        if pm["jumlah"]:
            out["pesan_pm_belum_dibalas"] = pm
        if komentar.masuk_jumlah(mem):
            out["komentar_notion_belum_ditangani"] = komentar.masuk(mem)
        return out
    if name == "tugas_ambil":
        pm = pesan.masuk(mem)
        if pm["jumlah"] and not args.get("record_id"):
            # Mention PM didahulukan: balas dulu, baru ambil tugas.
            return {"status": "BALAS_PM_DULU", **pm,
                    "lanjut": "Setelah semua dibalas dengan balas_pm, panggil tugas_ambil() lagi."}
        if komentar.masuk_jumlah(mem) and not args.get("record_id"):
            return {"status": "BALAS_KOMENTAR_DULU", **komentar.masuk(mem),
                    "lanjut": "Setelah semua ditangani (komentar_balas / komentar_tandai), panggil tugas_ambil() lagi."}
        return kantor.ambil(mem, mem.agent, args.get("record_id") or None)
    if name == "tugas_konteks":
        remote = kantor.hub()
        if remote:
            return remote.panggil("/v1/kartu/konteks", {"record_id": args["record_id"]})["data"]
        return kantor.Notion(mem.agent).konteks_kartu(args["record_id"])
    if name == "kartu_gambar":
        remote = kantor.hub()
        if remote:
            mime, raw = remote.panggil("/v1/kartu/gambar", args, gambar=True)
        else:
            mime, raw = kantor.Notion(mem.agent).gambar_kartu(args["record_id"], args["nama"], args.get("komentar_id"))
        return {"type": "image", "mimeType": mime, "data": base64.b64encode(raw).decode("ascii")}
    if name == "tugas_kumpulkan":
        return kantor.kumpulkan(mem, mem.agent, args["record_id"], list(args.get("files") or []), args["ringkasan"])
    if name == "tugas_putuskan":
        return kantor.putuskan(mem, mem.agent, args["record_id"], args["keputusan"],
                               int(args["pesan_id"]) if args.get("pesan_id") else None, args.get("catatan", ""),
                               args.get("komentar_id") or None)
    if name == "tugas_buat":
        return kantor.buat_tugas(mem, mem.agent, args["komentar_id"], args["judul"], args["brief"],
                                 args.get("prioritas", ""), args.get("tenggat", ""))
    if name == "komentar_masuk":
        return komentar.masuk(mem)
    if name == "komentar_balas":
        return komentar.balas(mem, args["komentar_id"], args["isi"], list(args.get("mention") or []))
    if name == "komentar_kirim":
        return komentar.kirim(mem, mem.agent, args["record_id"], args["isi"], list(args.get("mention") or []))
    if name == "komentar_tandai":
        return komentar.tandai(mem, args["komentar_id"])
    if name == "tugas_butuh_info":
        return kantor.butuh_info(mem, mem.agent, args["record_id"], args["question"], args.get("context", ""),
                                 bool(args.get("force", False)), args.get("reason", ""))
    raise KeyError(f"Tool tidak dikenal: {name}")


def handle(mem: Memory, msg: dict):
    method, mid = msg.get("method"), msg.get("id")
    if mid is None:  # notifikasi, tidak perlu dibalas
        return None
    if method == "initialize":
        pv = (msg.get("params") or {}).get("protocolVersion", "2025-06-18")
        result = {"protocolVersion": pv, "capabilities": {"tools": {}}, "serverInfo": SERVER_INFO}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        p = msg.get("params") or {}
        try:
            out = call_tool(mem, p.get("name", ""), p.get("arguments") or {})
            content = out if p.get("name") == "kartu_gambar" else {"type": "text", "text": dumps(out)}
            result = {"content": [content], "isError": False}
        except Exception as e:  # kembalikan error sebagai hasil tool agar agen bisa memperbaiki
            result = {"content": [{"type": "text", "text": f"Error: {e!r}"}], "isError": True}
    else:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"Method not found: {method}"}}
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def main():
    mem = Memory()
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        try:
            resp = handle(mem, msg)
        except Exception:
            traceback.print_exc(file=sys.stderr)
            resp = {"jsonrpc": "2.0", "id": msg.get("id"), "error": {"code": -32603, "message": "Internal error"}}
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
