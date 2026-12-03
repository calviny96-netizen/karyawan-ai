"""Klien Hub kantor untuk laptop karyawan (bot remote, mis. Rusdi di laptop Faiz).

Laptop TIDAK memegang token Discord/Drive. Semua itu dititipkan ke server lewat Hub dengan "kode kantor":
    .env laptop:  KANTOR_HUB_URL=https://hub.…   KANTOR_HUB_KODE=<kode dari admin>
Tanpa KANTOR_HUB_URL → aktif() False → kode memakai jalur lokal seperti biasa (instalasi server/admin).
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _env() -> dict:
    out = {}
    p = Path(os.environ.get("KANTOR_ENV_FILE") or ROOT / ".env")
    if p.exists():
        for line in p.read_text().splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                out[k.strip()] = v.strip()
    out.update({k: v for k, v in os.environ.items() if k.startswith("KANTOR_HUB_")})
    return out


def aktif() -> bool:
    return bool(_env().get("KANTOR_HUB_URL"))


class HubError(Exception):
    pass


def panggil(path: str, body: dict | None = None, data: bytes | None = None, header: dict | None = None,
            timeout: int = 60, *, gambar: bool = False) -> dict | tuple[str, bytes]:
    e = _env()
    url, kode = e.get("KANTOR_HUB_URL", "").rstrip("/"), e.get("KANTOR_HUB_KODE", "")
    if not url or not kode:
        raise HubError("Hub kantor belum diatur (KANTOR_HUB_URL / KANTOR_HUB_KODE di .env)")
    h = {"Authorization": f"Bearer {kode}", "User-Agent": "kantor-agen/1"}
    if data is None:
        data = json.dumps(body or {}).encode()
        h["Content-Type"] = "application/json"
    else:
        h["Content-Type"] = "application/octet-stream"
    h.update(header or {})
    req = urllib.request.Request(url + path, data=data, method="POST", headers=h)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            if gambar:
                mime = r.headers.get_content_type()
                limit = 30 * 1024 * 1024
                raw = r.read(limit + 1)
                if mime not in ("image/png", "image/jpeg", "image/gif", "image/webp") or len(raw) > limit:
                    raise HubError("Respons gambar Hub tidak didukung")
                return mime, raw
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as ex:
        try:
            msg = json.loads(ex.read()).get("error", "")
        except Exception:
            msg = str(ex)
        raise HubError(f"Hub menolak ({ex.code}): {msg}") from None
    except (urllib.error.URLError, TimeoutError, OSError) as ex:
        raise HubError(f"Server kantor tidak terjangkau (internet putus?): {ex}") from None


def drive_folder(nama: str) -> str:
    return panggil("/v1/drive/folder", {"nama": nama})["link"]


def drive_upload(nama_tugas: str, path: Path) -> str:
    """Upload satu file (folder dikemas tar.gz) ke folder Drive tugas lewat server."""
    import io
    import tarfile
    if path.is_dir():
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:gz") as t:
            t.add(path, arcname=path.name)
        data, nama, kemas = buf.getvalue(), path.name, "tar"
    else:
        data, nama, kemas = path.read_bytes(), path.name, "file"
    if len(data) > 200 * 1024 * 1024:
        raise HubError(f"{nama} lebih dari 200 MB")
    return panggil("/v1/drive/upload", data=data, timeout=900, header={
        "X-Tugas": urllib.parse.quote(nama_tugas), "X-Nama": urllib.parse.quote(nama), "X-Kemas": kemas})["nama"]


def detak(info: dict | None = None) -> dict:
    return panggil("/v1/detak", info or {}, timeout=20)
