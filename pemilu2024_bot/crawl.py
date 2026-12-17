"""Generic raw crawler for the KPU portals + ArcGIS REST walker.

Portal crawl (infopemilu.kpu.go.id, pemilu2024.datapemilu.id,
satupetadata.kpu.go.id/hasil_perhitungan, pemilu2024.kpu.go.id):
  BFS over same-host links; every HTML page is saved byte-for-byte, and
  every linked document/image (pdf/xlsx/csv/xml/zip/jpg/...) is downloaded
  as-is -- whatever format KPU publishes. External page links are not
  followed, but external *documents* (e.g. files on another KPU host) are
  still downloaded.

ArcGIS (Satu Peta Data KPU): walk {base}/rest/services catalogues and page
through every layer with query?f=geojson, saving each raw response page.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import urllib.parse
import urllib.request
from collections import deque
from html.parser import HTMLParser

from . import config
from .http import Fetcher


class _LinkParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links: list[str] = []

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        for attr in ("href", "src", "data-src"):
            if d.get(attr):
                self.links.append(d[attr])


def _host_allowed(host: str, seed_host: str) -> bool:
    return host == seed_host or host.endswith("." + seed_host) \
        or seed_host.endswith("." + host)


def _safe_rel(url: str, ext_hint: str = "") -> str:
    u = urllib.parse.urlparse(url)
    path = u.path.strip("/") or "index"
    parts = [re.sub(r"[^A-Za-z0-9._-]", "_", p) for p in path.split("/") if p]
    if not parts:
        parts = ["index"]
    name = parts[-1]
    if "." not in name:
        name += ext_hint or ".html"
    parts[-1] = name
    rel = os.path.join(u.netloc, *parts)
    if u.query:
        rel += "__q" + hashlib.sha1(u.query.encode()).hexdigest()[:8]
    return rel


def crawl_portal(fetcher: Fetcher, raw_dir: str, source: str, seeds: list[str],
                 max_pages: int = 200, max_depth: int = 4) -> dict:
    out_root = os.path.join(raw_dir, "crawl", source)
    counters = {"pages": 0, "docs": 0, "failed": 0}
    queue: deque[tuple[str, int]] = deque((s, 0) for s in seeds)
    seen: set[str] = set(seeds)
    used_names: dict[str, int] = {}

    def unique_dest(url: str, sub: str) -> str:
        rel = _safe_rel(url)
        base = os.path.join(out_root, sub, rel)
        n = used_names.get(base, 0)
        used_names[base] = n + 1
        if n:
            stem, ext = os.path.splitext(base)
            base = f"{stem}__{n}{ext}"
        return base

    while queue and counters["pages"] + counters["docs"] < max_pages * 4:
        url, depth = queue.popleft()
        host = urllib.parse.urlparse(url).netloc
        seed_hosts = [urllib.parse.urlparse(s).netloc for s in seeds]
        ext = url.rsplit("?", 1)[0].rsplit(".", 1)[-1].lower() \
            if "." in urllib.parse.urlparse(url).path.rsplit("/", 1)[-1] else ""
        is_doc = ext in config.DOC_EXTS
        dest = unique_dest(url, "files" if is_doc else "pages")
        try:
            path_before = dest
            fetcher.save_raw(url, dest, source=source)
        except Exception as e:
            counters["failed"] += 1
            print(f"[crawl:{source}] FAIL {url}: {e}")
            continue
        if is_doc:
            counters["docs"] += 1
            continue
        counters["pages"] += 1
        if depth >= max_depth or counters["pages"] >= max_pages:
            continue
        # parse the just-saved raw HTML for links
        try:
            html = open(dest, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        parser = _LinkParser()
        try:
            parser.feed(html)
        except Exception:
            pass
        # also catch JSON/API/document URLs embedded in inline scripts
        parser.links += re.findall(r'https?://[^\s"\'<>]+', html)
        for link in parser.links:
            absu = urllib.parse.urljoin(url, link)
            if absu.startswith(("javascript:", "mailto:", "#")):
                continue
            absu = absu.split("#")[0]
            p = urllib.parse.urlparse(absu)
            lext = p.path.rsplit(".", 1)[-1].lower() \
                if "." in p.path.rsplit("/", 1)[-1] else ""
            same_host = any(_host_allowed(p.netloc, sh) for sh in seed_hosts)
            if lext in config.DOC_EXTS:
                if absu not in seen:
                    seen.add(absu)
                    queue.append((absu, depth))
            elif same_host and absu not in seen:
                seen.add(absu)
                queue.append((absu, depth + 1))
    print(f"[crawl:{source}] {counters}")
    return counters


# ---------------------------------------------------------------- ArcGIS --

def arcgis_bases(base_url: str) -> list[str]:
    b = base_url.rstrip("/")
    cands = []
    if b.endswith("/rest/services"):
        cands.append(b)
    cands += [b + "/server/rest/services", b + "/arcgis/rest/services",
              b + "/rest/services"]
    return list(dict.fromkeys(cands))


def arcgis_services(fetcher: Fetcher, base_url: str) -> tuple[str, list[dict]]:
    """Return (working services-url, services list). Raises if none answer."""
    errors = []
    for cand in arcgis_bases(base_url):
        try:
            body, _ = fetcher.fetch(cand + "?f=json")
            data = json.loads(body)
            services = data.get("services", [])
            if isinstance(services, list):
                return cand, services
        except Exception as e:  # noqa: BLE001 - probe all candidates
            errors.append(f"{cand}: {e}")
    raise RuntimeError("no ArcGIS services catalog answered: " + "; ".join(errors))


def crawl_arcgis(fetcher: Fetcher, raw_dir: str, base_url: str,
                 page_size: int = 1000, max_features: int = 2_000_000) -> dict:
    services_url, services = arcgis_services(fetcher, base_url)
    root = os.path.join(raw_dir, "crawl", "satupetadata", "arcgis")
    os.makedirs(root, exist_ok=True)
    catalog = os.path.join(root, "_services.json")
    with open(catalog, "w", encoding="utf-8") as f:
        json.dump({"services_url": services_url, "services": services}, f,
                  ensure_ascii=False, indent=1)
    counters = {"layers": 0, "pages": 0, "features": 0, "failed": 0}
    for svc in services:
        svc_url = f"{services_url}/{svc['name']}/{svc['type']}"
        try:
            body, _ = fetcher.fetch(svc_url + "?f=json")
            meta = json.loads(body)
        except Exception as e:
            counters["failed"] += 1
            print(f"[arcgis] FAIL service {svc_url}: {e}")
            continue
        layers = meta.get("layers") or meta.get("tables") or []
        if not layers and "id" in meta:  # a single-layer service
            layers = [meta]
        for layer in layers:
            lid = layer.get("id")
            lname = re.sub(r"[^A-Za-z0-9._-]", "_", str(layer.get("name", lid)))
            counters["layers"] += 1
            offset, merged = 0, []
            while counters["features"] < max_features:
                q = urllib.parse.urlencode({
                    "where": "1=1", "outFields": "*", "returnGeometry": "true",
                    "f": "geojson", "resultOffset": offset,
                    "resultRecordCount": page_size, "orderByFields": "OBJECTID",
                })
                url = f"{svc_url}/{lid}/query?{q}"
                dest = os.path.join(root, lname, f"p{offset // page_size:05d}.json")
                try:
                    fetcher.save_raw(url, dest, source="satupetadata-arcgis")
                    page = json.load(open(dest, encoding="utf-8"))
                except Exception as e:
                    counters["failed"] += 1
                    print(f"[arcgis] FAIL {url}: {e}")
                    break
                feats = page.get("features", [])
                merged.extend(feats)
                counters["pages"] += 1
                counters["features"] += len(feats)
                if len(feats) < page_size:
                    break
                offset += page_size
            if merged:
                out = os.path.join(root, lname + ".geojson")
                with open(out, "w", encoding="utf-8") as f:
                    json.dump({"type": "FeatureCollection",
                               "features": merged}, f, ensure_ascii=False)
                print(f"[arcgis] {lname}: {len(merged)} features -> {out}")
    print(f"[arcgis] {counters}")
    return counters
