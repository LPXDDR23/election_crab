"""Flatten raw SIREKAP JSON into analysis-ready sheets.

Reads only already-downloaded raw files under data/raw/sirekap/hhcw and
emits, per election type:
  wide : one row per area/TPS JSON  (chart_<candidate> columns)
  long : one row per (area, candidate)  -- tidy format
Formats: csv (stdlib), jsonl (stdlib), xml (stdlib), xlsx (openpyxl if
installed; otherwise the CLI tells you to pip install openpyxl / use csv).
"""
from __future__ import annotations

import csv
import json
import os
import xml.etree.ElementTree as ET
from xml.dom import minidom

from . import config


def _wilayah_names(raw_root: str, code: str) -> dict[str, str]:
    idx = os.path.join(raw_root, "wilayah", code, "_index.json")
    names = {}
    if os.path.exists(idx):
        try:
            with open(idx, encoding="utf-8") as f:
                for n in json.load(f):
                    names[str(n.get("kode", ""))] = n.get("nama", "")
        except Exception:
            pass
    return names


def _area_columns(kode: str, names: dict[str, str]) -> dict:
    cols = {}
    for label, n in (("provinsi", 2), ("kabko", 4), ("kecamatan", 6),
                     ("kelurahan", 10)):
        if len(kode) >= n:
            cols[f"kode_{label}"] = kode[:n]
            cols[f"nama_{label}"] = names.get(kode[:n], "")
    return cols


def _records_from_obj(obj, base: dict) -> list[dict]:
    """Normalise one hhcw JSON document into flat wide records."""
    if isinstance(obj, list):
        out = []
        for item in obj:
            out.extend(_records_from_obj(item, base))
        return out
    if not isinstance(obj, dict):
        return []
    if isinstance(obj.get("data"), list):  # aggregate wrappers
        out = []
        for item in obj["data"]:
            out.extend(_records_from_obj(item, base))
        if out:
            return out
    rec = dict(base)
    kode = str(obj.get("kode") or obj.get("id") or base.get("kode", ""))
    if kode and kode != "nasional":
        rec["kode"] = kode
    for key, val in obj.items():
        if key == "chart" and isinstance(val, dict):
            for ck, cv in val.items():
                rec[f"chart_{ck}"] = cv
        elif key == "administrasi" and isinstance(val, dict):
            for ak, av in val.items():
                rec[f"adm_{ak}"] = av
        elif key == "progres" and isinstance(val, dict):
            for pk, pv in val.items():
                if not isinstance(pv, (dict, list)):
                    rec[f"progres_{pk}"] = pv
        elif key == "images" and isinstance(val, list):
            rec["images"] = ";".join(str(x) for x in val)
        elif key in ("chart", "administrasi", "progres", "data"):
            continue
        elif isinstance(val, (str, int, float, bool)) or val is None:
            rec[key] = val
    return [rec]


def collect_rows(raw_root: str) -> list[dict]:
    rows: list[dict] = []
    for tree in ("hhcw", "hr"):
        hhcw_root = os.path.join(raw_root, tree)
        if not os.path.isdir(hhcw_root):
            continue
        rows.extend(_collect_tree(raw_root, hhcw_root, tree))
    return rows


def _collect_tree(raw_root: str, hhcw_root: str, tree: str) -> list[dict]:
    rows: list[dict] = []
    for code in sorted(os.listdir(hhcw_root)):
        names = _wilayah_names(raw_root, code)
        code_dir = os.path.join(hhcw_root, code)
        if not os.path.isdir(code_dir):
            continue
        for level in config.LEVEL_NAMES:
            ldir = os.path.join(code_dir, level)
            if not os.path.isdir(ldir):
                continue
            for fname in sorted(os.listdir(ldir)):
                if not fname.endswith(".json"):
                    continue
                kode = fname[:-5]
                path = os.path.join(ldir, fname)
                try:
                    import gzip as _gz
                    with open(path, "rb") as f:
                        rawb = f.read()
                    if rawb[:2] == b"\x1f\x8b":
                        rawb = _gz.decompress(rawb)
                    obj = json.loads(rawb.decode("utf-8"))
                except Exception as e:
                    print(f"[export] skip unreadable {path}: {e}")
                    continue
                base = {"tree": tree, "jenis_code": code, "level": level,
                        "kode": kode,
                        "source_file": os.path.relpath(path, raw_root)}
                base.update(_area_columns(kode, names))
                rows.extend(_records_from_obj(obj, base))
    return rows


def to_long(rows: list[dict]) -> list[dict]:
    out = []
    for r in rows:
        chart = {k: v for k, v in r.items() if k.startswith("chart_")}
        if not chart:
            out.append({**r, "candidate_key": "", "votes": ""})
            continue
        meta = {k: v for k, v in r.items() if not k.startswith("chart_")}
        for k, v in chart.items():
            out.append({**meta, "candidate_key": k[len("chart_"):], "votes": v})
    return out


def _columns(rows: list[dict]) -> list[str]:
    cols, seen = [], set()
    for r in rows:
        for k in r:
            if k not in seen:
                seen.add(k)
                cols.append(k)
    return cols


def write_csv(rows: list[dict], path: str):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    cols = _columns(rows)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)


def write_jsonl(rows: list[dict], path: str):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def write_xml(rows: list[dict], path: str, root_tag="pemilu2024"):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    root = ET.Element(root_tag)
    for r in rows:
        row_el = ET.SubElement(root, "row")
        for k, v in r.items():
            el = ET.SubElement(row_el, re_tag(k))
            el.text = "" if v is None else str(v)
    rough = ET.tostring(root, encoding="utf-8")
    pretty = minidom.parseString(rough).toprettyxml(encoding="utf-8")
    with open(path, "wb") as f:
        f.write(pretty)


def re_tag(name: str) -> str:
    import re
    tag = re.sub(r"[^A-Za-z0-9_.-]", "_", str(name))
    return tag if tag and tag[0].isalpha() else "_" + tag


def write_xlsx(rows: list[dict], path: str):
    try:
        from openpyxl import Workbook
    except ImportError as e:
        raise RuntimeError(
            "xlsx export needs openpyxl: pip install openpyxl "
            "(or use --format csv,xml,jsonl)"
        ) from e
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    wb = Workbook()
    groups: dict[tuple[str, str], list[dict]] = {}
    for r in rows:
        key = (f"{r.get('tree','hhcw')}_{r.get('jenis_code','?')}",
               r.get("level", "?"))
        groups.setdefault(key, []).append(r)
    first = True
    for (code, level), grows in sorted(groups.items()):
        ws = wb.active if first else wb.create_sheet()
        first = False
        ws.title = f"{code}_{level}"[:31]
        cols = _columns(grows)
        ws.append(cols)
        for r in grows:
            ws.append([r.get(c, "") for c in cols])
    wb.save(path)


def export_all(raw_root: str, out_dir: str, formats: list[str],
               layout: str = "wide") -> dict[str, str]:
    rows = collect_rows(raw_root)
    if layout == "long":
        rows = to_long(rows)
    written = {}
    for fmt in formats:
        fmt = fmt.lower()
        path = os.path.join(out_dir, f"pemilu2024_{layout}.{fmt}")
        if fmt == "csv":
            write_csv(rows, path)
        elif fmt == "jsonl":
            write_jsonl(rows, path)
        elif fmt == "xml":
            write_xml(rows, path)
        elif fmt == "xlsx":
            write_xlsx(rows, path)
        else:
            raise ValueError(f"unknown format {fmt!r} (csv,jsonl,xml,xlsx)")
        written[fmt] = f"{path} ({len(rows)} rows)"
        print(f"[export:{layout}] {fmt}: {path} ({len(rows)} rows)")
    return written
