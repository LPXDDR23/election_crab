"""Wayback Machine recovery for the SIREKAP object tree.

As of the Dec-2026 live probe, sirekap-obj-data.kpu.go.id (and
pemilu2024.kpu.go.id) no longer resolve to a live origin: public DNS
returns CNAME -> offline.specialcdnstatus.com -> 169.254.254.254.
The Feb-Apr 2024 captures in web.archive.org still hold the raw JSON
(and C-form images). This module lists captures via the CDX API for a
URL prefix, keeps the latest capture per original URL, and downloads
each capture byte-for-byte (`/web/{ts}id_/...`) into the SAME raw
layout the live scraper uses, so `export` works unchanged.

Scope archives by --provinsi (e.g. 11) or --limit: a whole-country
hhcw prefix is millions of URLs.
"""
from __future__ import annotations

import json
import os
import re
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed

from . import config, sirekap
from .http import Fetcher

CDX = "https://web.archive.org/cdx/search/cdx"
WAYBACK = "https://web.archive.org/web"


def cdx_rows(fetcher: Fetcher, prefix_url: str, frm: str = "20240201",
             to: str = "20251231", match: str = "prefix") -> list[dict]:
    q = urllib.parse.urlencode({
        "url": prefix_url, "matchType": match, "output": "json",
        "fl": "timestamp,original,statuscode,mimetype",
        "filter": "statuscode:200", "from": frm, "to": to,
        "collapse": "urlkey", "limit": 200000,
    })
    body, _ = fetcher.fetch(f"{CDX}?{q}")
    data = json.loads(body.decode("utf-8", "replace"))
    if not data:
        return []
    rows = data[1:] if data and isinstance(data[0], list) else data
    out = []
    for r in rows:
        if isinstance(r, dict):
            out.append(r)
        else:  # [timestamp, original, statuscode, mimetype]
            out.append({"timestamp": r[0], "original": r[1],
                        "statuscode": r[2] if len(r) > 2 else "200",
                        "mimetype": r[3] if len(r) > 3 else ""})
    return out


def latest_per_url(rows: list[dict]) -> dict[str, str]:
    """original URL -> latest timestamp (CDX collapse may keep any)."""
    best: dict[str, str] = {}
    for r in rows:
        orig, ts = r.get("original", ""), str(r.get("timestamp", ""))
        if orig and (orig not in best or ts > best[orig]):
            best[orig] = ts
    return best


def resolve_latest(fetcher: Fetcher, original: str) -> str | None:
    rows = cdx_rows(fetcher, original, match="exact", frm="20240201",
                    to="20251231")
    if not rows:
        # cdx_rows used collapse=urlkey; for exact match that is fine, but
        # the row set may hold the earliest capture: re-query unbounded
        # is unnecessary for images (any 200 capture is the same scan).
        return None
    return max(str(r.get("timestamp", "")) for r in rows)


def _level_of(kode: str) -> str:
    return {2: "provinsi", 4: "kabko", 6: "kecamatan",
            10: "kelurahan", 13: "tps"}.get(len(kode), "nasional")


def mirror_dest(raw_dir: str, original: str) -> str:
    """Map a captured sirekap-obj-data URL to the live-scraper raw layout."""
    path = urllib.parse.urlparse(original).path
    m = re.match(r"/wilayah/pemilu/([^/]+)/(.+)$", path)
    if m:
        return os.path.join(raw_dir, "wilayah", m.group(1), m.group(2))
    m = re.match(r"/pemilu/(hhcw|hr)/([^/]+)\.json$", path)
    if m:  # national aggregate: /pemilu/hhcw/ppwp.json
        return os.path.join(raw_dir, m.group(1), m.group(2), "nasional",
                            "nasional.json")
    m = re.search(r"/pemilu/([^/]+)/\d[^/]*(?:/.*)?/(\d{10,13})-[^/]+"
                  r"\.(jpe?g|png|webp|tif?f|pdf)$", path)
    if m:  # sirekap-obj-formc C-form scans: /{shard}/pemilu/{code}/…/{tps}-ts-uuid.jpg
        fname = path.rsplit("/", 1)[-1]
        return os.path.join(raw_dir, "images", m.group(1), m.group(2), fname)
    m = re.match(r"/pemilu/(hhcw|hr)/([^/]+)/?(.*)$", path)
    if m:
        tree, code, rest = m.groups()
        if not rest:  # national aggregate {code}.json
            return os.path.join(raw_dir, tree, code, "nasional",
                                "nasional.json")
        if rest.endswith(".json"):
            segs = rest[:-5].split("/")
            kode = segs[-1]
            return os.path.join(raw_dir, tree, code, _level_of(kode),
                                kode + ".json")
        # image / other file under a TPS or kelurahan dir
        segs = rest.split("/")
        parent = segs[-2] if len(segs) > 1 else code
        return os.path.join(raw_dir, "images", code, parent, segs[-1])
    return os.path.join(raw_dir, "misc",
                        path.strip("/").replace("/", "__") or "index")


def all_timestamps(fetcher: Fetcher, original: str) -> list[str]:
    """Every capture timestamp (newest first) for one exact URL."""
    q = urllib.parse.urlencode({
        "url": original, "output": "json",
        "fl": "timestamp,statuscode", "filter": "statuscode:200",
        "from": "20240201", "to": "20251231",
    })
    body, _ = fetcher.fetch(f"{CDX}?{q}")
    data = json.loads(body.decode("utf-8", "replace"))
    stamps = [str(r[0]) for r in data[1:] if isinstance(r, list)]
    return sorted(stamps, reverse=True)


def _download_one(fetcher: Fetcher, raw_dir: str, original: str, ts: str,
                  source: str = "wayback") -> str:
    """Download a capture, falling back across timestamps/suffixes:
    some CDX-listed captures 404 on replay (unindexed WARC, revisit...)."""
    dest = mirror_dest(raw_dir, original)
    stamps = [ts]
    last_err = None
    tried = 0
    while tried < len(stamps) and tried < 6:
        stamp = stamps[tried]
        tried += 1
        for suffix in ("id_", "if_", ""):
            url = f"{WAYBACK}/{stamp}{suffix}/{original}"
            try:
                return fetcher.save_raw(url, dest, source=source,
                                        force=(tried > 1 or suffix != "id_"))
            except Exception as e:  # noqa: BLE001 - try next capture form
                last_err = e
        if tried == 1:  # first timestamp failed: fetch all, newest first
            try:
                stamps += [t for t in all_timestamps(fetcher, original)
                           if t != ts]
            except Exception:
                break
    raise RuntimeError(f"all archive replays failed for {original}: {last_err}")


def run_archive(fetcher: Fetcher, raw_dir: str, codes: list[str],
                scopes: list[str], provinsi: list[str] | None = None,
                trees: list[str] | None = None, images: bool = False,
                limit: int | None = None,
                frm: str = "20240201", to: str = "20251231") -> dict:
    trees = trees or ["hhcw"]
    counters = {"listed": 0, "ok": 0, "failed": 0, "images_ok": 0}
    jobs: list[tuple[str, str]] = []  # (original, timestamp)

    def add_prefix(prefix: str):
        rows = cdx_rows(fetcher, prefix, frm=frm, to=to)
        latest = latest_per_url(rows)
        counters["listed"] += len(latest)
        jobs.extend(sorted(latest.items()))
        print(f"[archive] {prefix}: {len(latest)} unique URLs captured")

    for code in codes:
        base = config.SIREKAP_OBJ
        if "wilayah" in scopes:
            if provinsi:
                for p in provinsi:
                    add_prefix(f"{base}/wilayah/pemilu/{code}/{p}")
                root = f"{base}/wilayah/pemilu/{code}/0.json"
                ts = resolve_latest(fetcher, root)
                if ts:
                    jobs.append((root, ts))
            else:
                add_prefix(f"{base}/wilayah/pemilu/{code}/")
        for tree in trees:
            if "hhcw" in scopes or "hr" in scopes or "all" in scopes:
                for p in provinsi or [""]:
                    add_prefix(f"{base}/pemilu/{tree}/{code}/{p}")
        if "images" in scopes:
            for p in provinsi or [""]:
                add_prefix(f"{base}/pemilu/hhcw/{code}/{p}")

    if provinsi and ("wilayah" in scopes):
        jobs = [j for j in jobs if any(f"/{p}/" in j[0] or j[0].endswith(f"/{p}.json")
                                       or f"/{p}.json" in j[0] for p in provinsi)]
    # wilayah root lists provinces: always fetch it first (names for export)
    jobs.sort(key=lambda j: (not j[0].endswith("/0.json"), j[0]))
    if limit:
        jobs = jobs[:limit]
    print(f"[archive] downloading {len(jobs)} captures (latest per URL)...")

    def job(item):
        original, ts = item
        return original, _download_one(fetcher, raw_dir, original, ts)

    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(job, j): j for j in jobs}
        for fut in as_completed(futs):
            original, _ts = futs[fut]
            try:
                dest = fut.result()
                counters["ok"] += 1
            except Exception as e:
                counters["failed"] += 1
                print(f"[archive] FAIL {original}: {e}")
                continue
            if images and dest.endswith(".json") and "/tps/" in dest:
                try:
                    with open(dest, encoding="utf-8") as f:
                        data = json.load(f)
                except Exception:
                    continue
                for img in sirekap.image_urls_in(data):
                    try:
                        ts = resolve_latest(fetcher, img)
                        if ts:
                            _download_one(fetcher, raw_dir, img, ts,
                                          source="wayback-images")
                            counters["images_ok"] += 1
                    except Exception as e:
                        print(f"[archive-img] FAIL {img}: {e}")
    print(f"[archive] {counters}")
    return counters
