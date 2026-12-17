"""List and download monthly CNPJ releases from Receita Federal's public Nextcloud share."""
from __future__ import annotations

import logging
import re
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import unquote

import requests

from .layout import WEBDAV_ROOT

log = logging.getLogger(__name__)
DAV = "{DAV:}"
MONTH_RE = re.compile(r"^\d{4}-\d{2}$")
PROPFIND_BODY = (
    '<?xml version="1.0"?><d:propfind xmlns:d="DAV:"><d:prop>'
    "<d:getcontentlength/><d:getlastmodified/><d:resourcetype/></d:prop></d:propfind>"
)
# Files the panel needs from each release.
NEEDED = [f"Estabelecimentos{i}.zip" for i in range(10)] + ["Municipios.zip", "Cnaes.zip"]


def _session() -> requests.Session:
    s = requests.Session()
    s.headers["User-Agent"] = "cnpj-food-retail-panel (academic research; replication script)"
    return s


def propfind(url: str, session: requests.Session | None = None, retries: int = 5) -> list[dict]:
    """One WebDAV PROPFIND (Depth: 1). Returns [{name, size, modified, is_dir}] for the children."""
    s = session or _session()
    for attempt in range(retries):
        try:
            r = s.request("PROPFIND", url, data=PROPFIND_BODY, headers={"Depth": "1"}, timeout=60)
            r.raise_for_status()
            return parse_propfind(r.text, url)
        except (requests.RequestException, ET.ParseError) as e:   # the server sometimes answers with a broken page
            if attempt == retries - 1:
                raise
            wait = 2 ** attempt * 5
            log.warning("PROPFIND %s failed (%s); retrying in %ss", url, e, wait)
            time.sleep(wait)


def parse_propfind(xml_text: str, url: str) -> list[dict]:
    root = ET.fromstring(xml_text)
    requested = "/" + unquote(url.split("://", 1)[-1].split("/", 1)[-1]).strip("/")
    out = []
    for resp in root.iter(f"{DAV}response"):
        href = "/" + unquote(resp.findtext(f"{DAV}href", "")).strip("/")
        if href == requested:          # the folder being listed
            continue
        prop = resp.find(f".//{DAV}prop")
        size = prop.findtext(f"{DAV}getcontentlength") if prop is not None else None
        is_dir = prop is not None and prop.find(f"{DAV}resourcetype/{DAV}collection") is not None
        out.append({
            "name": href.split("/")[-1],
            "size": int(size) if size else None,
            "modified": prop.findtext(f"{DAV}getlastmodified") if prop is not None else None,
            "is_dir": is_dir,
        })
    return out


def list_months(session: requests.Session | None = None) -> list[str]:
    """All release folders (YYYY-MM) on the share, oldest first."""
    items = propfind(WEBDAV_ROOT + "/", session)
    return sorted(i["name"] for i in items if i["is_dir"] and MONTH_RE.match(i["name"]))


def list_files(month: str, session: requests.Session | None = None) -> dict[str, int]:
    """{file name: size in bytes} for one release."""
    items = propfind(f"{WEBDAV_ROOT}/{month}/", session)
    return {i["name"]: i["size"] for i in items if not i["is_dir"]}


def download_file(url: str, dest: Path, expected_size: int | None, session: requests.Session | None = None,
                  retries: int = 8, chunk: int = 4 << 20) -> Path:
    """Resumable download (HTTP Range). Skips a file already complete. Verifies the byte count."""
    s = session or _session()
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_suffix(dest.suffix + ".part")
    if dest.exists() and (expected_size is None or dest.stat().st_size == expected_size):
        return dest
    for attempt in range(retries):
        have = part.stat().st_size if part.exists() else 0
        if expected_size is not None and have == expected_size:
            break
        headers = {"Range": f"bytes={have}-"} if have else {}
        try:
            with s.get(url, headers=headers, stream=True, timeout=(30, 300)) as r:
                if have and r.status_code == 200:      # server ignored Range: start over
                    have = 0
                    part.unlink(missing_ok=True)
                r.raise_for_status()
                with open(part, "ab") as f:
                    for block in r.iter_content(chunk):
                        f.write(block)
            if expected_size is None or part.stat().st_size == expected_size:
                break
            log.warning("%s: %s of %s bytes; resuming", dest.name, part.stat().st_size, expected_size)
        except requests.RequestException as e:
            wait = min(300, 2 ** attempt * 10)
            log.warning("%s: %s; retrying in %ss", dest.name, e, wait)
            time.sleep(wait)
    else:
        raise RuntimeError(f"could not download {url} after {retries} attempts")
    size = part.stat().st_size
    if expected_size is not None and size != expected_size:
        raise RuntimeError(f"{dest.name}: got {size} bytes, expected {expected_size}")
    part.rename(dest)
    return dest


def _fetch_range(url: str, part: Path, start: int, end: int, retries: int = 10, chunk: int = 4 << 20) -> None:
    """Download bytes [start, end] of url into part, resuming from what part already holds."""
    want = end - start + 1
    for attempt in range(retries):
        have = part.stat().st_size if part.exists() else 0
        if have == want:
            return
        if have > want:
            part.unlink()
            have = 0
        try:
            with _session().get(url, headers={"Range": f"bytes={start + have}-{end}"}, stream=True, timeout=(30, 300)) as r:
                if r.status_code != 206:
                    raise requests.HTTPError(f"expected 206 Partial Content, got {r.status_code}")
                with open(part, "ab") as f:
                    for block in r.iter_content(chunk):
                        f.write(block)
        except requests.RequestException as e:
            wait = min(300, 2 ** attempt * 5)
            log.warning("%s bytes %s-%s: %s; retrying in %ss", part.name, start, end, e, wait)
            time.sleep(wait)
    if not part.exists() or part.stat().st_size != want:
        raise RuntimeError(f"could not download {url} bytes {start}-{end}")


def download_month(month: str, raw_dir: Path, session: requests.Session | None = None, workers: int = 12,
                   segment: int = 128 << 20) -> list[Path]:
    """Download the files the panel needs for one release into raw_dir/YYYY-MM/.

    Receita's server limits each connection (about 0.85 MB/s in Dec 2026) but not the number of connections.
    Every file is split into segments of up to 128 MB, fetched in parallel with HTTP Range requests, then
    joined and checked against the size the share reports. Interrupted segments resume.
    """
    from concurrent.futures import ThreadPoolExecutor
    sizes = list_files(month, session or _session())
    missing = [n for n in NEEDED if n not in sizes]
    if missing:
        raise RuntimeError(f"{month}: release is missing {missing}")
    # Receita sometimes posts a corrected copy beside a broken file, e.g. 2023-08 has
    # Estabelecimentos6-RF0819000032530.zip next to a truncated Estabelecimentos6.zip. Prefer the corrected copy.
    source = {n: n for n in NEEDED}
    for n in NEEDED:
        stem = n[:-4]
        alts = sorted(k for k in sizes if k.startswith(stem + "-") and k.endswith(".zip"))
        if alts:
            source[n] = alts[-1]
            log.warning("%s: using corrected file %s in place of %s", month, alts[-1], n)
    sizes = {n: sizes[source[n]] for n in NEEDED}
    folder = raw_dir / month
    folder.mkdir(parents=True, exist_ok=True)
    jobs, plan = [], {}
    for name in NEEDED:
        dest, size = folder / name, sizes[name] or 0
        if dest.exists() and dest.stat().st_size == size:
            continue
        parts = []
        for k, a in enumerate(range(0, max(size, 1), segment)):
            part = folder / f"{name}.seg{k:03d}"
            parts.append(part)
            jobs.append((f"{WEBDAV_ROOT}/{month}/{source[name]}", part, a, min(a + segment, size) - 1))
        plan[name] = parts
    total = sum(sizes[n] or 0 for n in plan)
    log.info("%s: downloading %d files, %.2f GB, in %d segments, %d at a time", month, len(plan), total / 1e9, len(jobs), workers)
    with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        list(ex.map(lambda j: _fetch_range(*j), jobs))
    for name, parts in plan.items():
        dest = folder / name
        tmp = dest.with_suffix(dest.suffix + ".part")
        with open(tmp, "wb") as out:
            for part in parts:
                with open(part, "rb") as f:
                    while block := f.read(16 << 20):
                        out.write(block)
        if tmp.stat().st_size != (sizes[name] or 0):
            raise RuntimeError(f"{month}/{name}: joined {tmp.stat().st_size} bytes, expected {sizes[name]}")
        tmp.replace(dest)
        for part in parts:
            part.unlink()
    return [folder / n for n in NEEDED]
