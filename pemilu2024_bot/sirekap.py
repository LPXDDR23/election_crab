"""SIREKAP (sirekap-obj-data.kpu.go.id) raw scraper.

Two JSON trees, per election-type code (ppwp/pprp/pprd1/pprd2/...):
  wilayah/pemilu/{code}/...   administrative tree:
                              0.json -> provinces, {prov}.json -> kab/kota,
                              {prov}/{kab}.json -> kecamatan,
                              .../{kec}.json -> desa/kelurahan,
                              .../{kel}.json -> TPS list
  pemilu/hhcw/{code}/...      vote counts ("hasil hitung C"): aggregate JSON
                              per wilayah level and per TPS (TPS JSON also
                              carries `images`: scanned C-form documents).

Every response body is saved byte-for-byte under data/raw/sirekap/.
Resume / de-duplication is handled by http.State.
"""
from __future__ import annotations

import json
import os
import re
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed

from . import config
from .http import Fetcher, State

LEVEL_BY_LEN = {l["kode_len"]: l["name"] for l in config.LEVELS}


def segments(kode: str) -> list[str]:
    """'1101010001' -> ['11','1101','110101','1101010001'] style segments."""
    cuts = [2, 4, 6, 10]
    segs = [kode[:c] for c in cuts if len(kode) >= c]
    if kode not in segs:
        segs.append(kode)
    return segs


def seg_path(kode: str) -> str:
    """'1101010001' -> '11/1101/110101/1101010001' (dirs + final segment)."""
    return "/".join(segments(kode))


def wilayah_children_url(code: str, parent_kode: str) -> str:
    if not parent_kode:
        return f"{config.SIREKAP_OBJ}/wilayah/pemilu/{code}/0.json"
    return f"{config.SIREKAP_OBJ}/wilayah/pemilu/{code}/{seg_path(parent_kode)}.json"


def hhcw_url(code: str, kode: str, tree: str = "hhcw") -> str:
    """tree: 'hhcw' (per-TPS count input) or 'hr' (hasil rekapitulasi)."""
    if not kode:
        return f"{config.SIREKAP_OBJ}/pemilu/{tree}/{code}.json"
    return f"{config.SIREKAP_OBJ}/pemilu/{tree}/{code}/{seg_path(kode)}.json"


def discover_jenis_code(fetcher: Fetcher, jenis_key: str) -> str | None:
    """Return the first candidate code whose wilayah root answers 200."""
    for cand in config.ELECTION_TYPES[jenis_key]["codes"]:
        url = wilayah_children_url(cand, "")
        try:
            fetcher.fetch(url)
            return cand
        except Exception:
            continue
    return None


def _parse_json_file(path: str):
    import gzip as _gz
    with open(path, "rb") as f:
        raw = f.read()
    if raw[:2] == b"\x1f\x8b":  # older captures saved gzip-encoded
        raw = _gz.decompress(raw)
    return json.loads(raw.decode("utf-8"))


def _load_or_fetch(fetcher: Fetcher, url: str, dest: str, force=False):
    fetcher.save_raw(url, dest, source="sirekap", force=force)
    return _parse_json_file(dest)


def walk_wilayah(fetcher: Fetcher, raw_dir: str, code: str,
                 max_level: str = "tps", provinsi_filter: list[str] | None = None,
                 limit: int | None = None) -> list[dict]:
    """BFS the wilayah tree; save every level file raw; return flat node list.

    Node: {kode, nama, tingkat, level, parent_kode, jenis_code}
    """
    wanted = config.LEVEL_NAMES[: config.LEVEL_NAMES.index(max_level) + 1]
    nodes: list[dict] = []
    parents = [""]  # root
    for level in wanted:
        if level == "nasional":
            continue
        level_nodes: list[dict] = []
        jobs = []
        for parent in parents:
            if provinsi_filter and parent and not any(
                parent.startswith(p) for p in provinsi_filter
            ):
                continue
            url = wilayah_children_url(code, parent)
            dest = os.path.join(raw_dir, "wilayah", code,
                                (parent or "0") + ".json")
            rel = os.path.join("wilayah", code, (parent or "0") + ".json")
            jobs.append((url, dest, parent, rel))
        with ThreadPoolExecutor(max_workers=8) as ex:
            futs = {ex.submit(_load_or_fetch_list, fetcher, u, d): (u, d, p)
                    for (u, d, p, _r) in jobs}
            for fut in as_completed(futs):
                url, dest, parent = futs[fut]
                try:
                    items = fut.result()
                except Exception as e:
                    print(f"[wilayah] FAIL {url}: {e}")
                    continue
                for it in items or []:
                    kode = str(it.get("kode", ""))
                    if provinsi_filter and not any(
                        kode.startswith(p) for p in provinsi_filter
                    ):
                        continue
                    node = {
                        "kode": kode, "nama": it.get("nama", ""),
                        "tingkat": it.get("tingkat", ""), "level": level,
                        "parent_kode": parent, "jenis_code": code,
                        "id_": it.get("id"),
                    }
                    level_nodes.append(node)
                    nodes.append(node)
        level_nodes.sort(key=lambda n: n["kode"])
        if limit:
            level_nodes = level_nodes[:limit]
            nodes = nodes[: nodes.index(level_nodes[-1]) + 1] if level_nodes else nodes
        parents = [n["kode"] for n in level_nodes]
        print(f"[wilayah:{code}] {level}: {len(level_nodes)} nodes")
        if not parents:
            break
    return nodes


def _load_or_fetch_list(fetcher: Fetcher, url: str, dest: str):
    fetcher.save_raw(url, dest, source="sirekap")
    data = _parse_json_file(dest)
    return data if isinstance(data, list) else data.get("data", []) \
        if isinstance(data, dict) else []


IMAGE_RE = re.compile(r"https?://\S+?\.(jpe?g|png|webp|tif?f|pdf)(\?\S*)?$", re.I)


def image_urls_in(obj) -> list[str]:
    """Collect scanned-form URLs: `images` lists + any URL-looking values."""
    found: list[str] = []

    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k.lower() in ("images", "image", "img", "foto", "pindai",
                                 "scan") and isinstance(v, list):
                    found.extend(x for x in v if isinstance(x, str))
                else:
                    walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
        elif isinstance(o, str) and IMAGE_RE.match(o):
            found.append(o)

    walk(obj)
    seen, out = set(), []
    for u in found:
        if u not in seen:
            seen.add(u)
            out.append(u)
    return out


def _ext_of(url: str, fallback: str = "bin") -> str:
    path = urllib.parse.urlparse(url).path
    ext = path.rsplit(".", 1)[-1].lower() if "." in path else fallback
    return ext if re.fullmatch(r"[a-z0-9]{2,5}", ext) else fallback


def scrape_hhcw(fetcher: Fetcher, raw_dir: str, code: str, nodes: list[dict],
                levels: list[str], images: bool = False,
                limit: int | None = None, provinsi_filter=None,
                tree: str = "hhcw") -> dict:
    """Fetch aggregate + TPS vote JSON (raw). Returns counters."""
    targets: list[tuple[str, str]] = []  # (level, kode)
    if "nasional" in levels:
        targets.append(("nasional", ""))
    for n in nodes:
        if n["level"] in levels:
            targets.append((n["level"], n["kode"]))
    if limit:
        targets = targets[:limit]
    if provinsi_filter:
        targets = [t for t in targets
                   if not t[1] or any(t[1].startswith(p) for p in provinsi_filter)]

    counters = {"ok": 0, "failed": 0, "images_ok": 0, "images_failed": 0}

    def job(level_kode):
        level, kode = level_kode
        url = hhcw_url(code, kode, tree)
        name = (kode or "nasional") + ".json"
        dest = os.path.join(raw_dir, tree, code, level, name)
        fetcher.save_raw(url, dest, source="sirekap", jenis=code, level=level)
        return level, kode, dest

    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = {ex.submit(job, t): t for t in targets}
        for fut in as_completed(futs):
            level, kode = futs[fut]
            try:
                _lvl, _kode, dest = fut.result()
                counters["ok"] += 1
            except Exception as e:
                counters["failed"] += 1
                print(f"[hhcw:{code}] FAIL {level} {kode}: {e}")
                continue
            if images and level == "tps":
                try:
                    data = _parse_json_file(dest)
                except Exception:
                    continue
                for i, img in enumerate(image_urls_in(data)):
                    idest = os.path.join(raw_dir, "images", code, kode,
                                         f"{i:02d}.{_ext_of(img)}")
                    try:
                        fetcher.save_raw(img, idest, source="sirekap-images",
                                         jenis=code, level="tps")
                        counters["images_ok"] += 1
                    except Exception as e:
                        counters["images_failed"] += 1
                        print(f"[img:{code}] FAIL {img}: {e}")
    print(f"[hhcw:{code}] {counters}")
    return counters


def build_wilayah_index(raw_dir: str, code: str) -> str:
    """Rebuild _index.json from wilayah files already on disk (archive mode
    downloads files without walking, so nodes are derived from filenames:
    0.json -> provinsi parent '', 11.json -> kabko parent '11', ...)."""
    root = os.path.join(raw_dir, "wilayah", code)
    nodes: list[dict] = []
    if os.path.isdir(root):
        for dirpath, _dirs, files in os.walk(root):
            for fname in sorted(files):
                if not fname.endswith(".json") or fname == "_index.json":
                    continue
                rel = os.path.relpath(os.path.join(dirpath, fname), root)
                parent = "" if rel == "0.json" else \
                    rel[:-5].replace(os.sep, "/").split("/")[-1]
                level = LEVEL_BY_LEN.get(len(parent) + 2, "provinsi") \
                    if parent else "provinsi"
                if len(parent) == 2:
                    level = "kabko"
                elif len(parent) == 4:
                    level = "kecamatan"
                elif len(parent) == 6:
                    level = "kelurahan"
                elif len(parent) >= 10:
                    level = "tps"
                try:
                    items = _parse_json_file(os.path.join(dirpath, fname))
                except Exception:
                    continue
                if not isinstance(items, list):
                    continue
                for it in items:
                    nodes.append({"kode": str(it.get("kode", "")),
                                  "nama": it.get("nama", ""),
                                  "tingkat": it.get("tingkat", ""),
                                  "level": level, "parent_kode": parent,
                                  "jenis_code": code, "id_": it.get("id")})
    nodes.sort(key=lambda n: n["kode"])
    return save_wilayah_index(raw_dir, code, nodes)


def save_wilayah_index(raw_dir: str, code: str, nodes: list[dict]) -> str:
    path = os.path.join(raw_dir, "wilayah", code, "_index.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(nodes, f, ensure_ascii=False, indent=1)
    return path
