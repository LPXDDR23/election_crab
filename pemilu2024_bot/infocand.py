"""infopemilu.kpu.go.id legislative candidate lists (LIVE source).

Endpoints (discovered from the portal's own DataTables AJAX):
  DPR:      Dcs_dpr/GetDapilOptions_dprri  + Dcs_dpr?kode_dapil=        (84 dapils)
  DPRD prov:Dcs_dprprov/GetDapilOptions_dprprov + Dcs_dprprov?kode_dapil=  (301 dapils)
  DPRD kab: Dcs_dprd/GetDapilOptions_dprdkabko + Dcs_dprdkabko?kode_dapil=
  DPD:      Dcs_dpd/GetDapilOptions        + Dcs_dpd?kode_pro=

Each candidate row: party, dapil, nomor urut, caleg photo URL (image),
name, gender, address. Final (DCT) lists live at Dct_dpr / Dct_dprprov /
Dct_dprd / Dct_dpd with the same shape.

Raw JSON saved under data/raw/infopemilu/caleg/<jenis>/dapil/<kode>.json
and caleg photos under data/raw/infopemilu/photos/<jenis>/<kode>/NN.ext.
Resume via http.State.
"""
from __future__ import annotations

import json
import os
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from html.parser import HTMLParser

from . import config
from .export import _columns, write_csv, write_jsonl, write_xml, write_xlsx
from .http import Fetcher, State

BASE = config.INFOP_EMILU + "/Pemilu"

CALEG: dict[str, dict] = {
    "dpr": {
        "base": "Dcs_dpr", "opt": "GetDapilOptions_dprri", "cand": "Dcs_dpr",
        "param": "kode_dapil", "label_id": "DPR RI", "label_en": "House of Representatives",
    },
    "dprd_prov": {
        "base": "Dcs_dprprov", "opt": "GetDapilOptions_dprprov", "cand": "Dcs_dprprov",
        "param": "kode_dapil", "label_id": "DPRD Provinsi", "label_en": "Provincial DPRD",
    },
    "dprd_kabko": {
        "base": "Dcs_dprd", "opt": "GetDapilOptions_dprdkabko", "cand": "Dcs_dprdkabko",
        "param": "kode_dapil", "label_id": "DPRD Kab/Kota", "label_en": "City/Regency DPRD",
    },
    "dpd": {
        "base": "Dcs_dpd", "opt": "GetDapilOptions", "cand": "Dcs_dpd",
        "param": "kode_pro", "label_id": "DPD", "label_en": "Regional Representative Council",
    },
}


def _clean(html: str) -> str:
    text = re.sub(r"<[^>]+>", " ", html or "")
    text = re.sub(r"&nbsp;", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _attrs(html: str) -> dict:
    out = {}
    for m in re.finditer(r'([A-Za-z-]+)=["\']([^"\']*)["\']', html or ""):
        out[m.group(1)] = m.group(2)
    return out


def parse_caleg_rows(obj) -> list[dict]:
    """infopemilu returns {"data": [[html_cell, ...], ...]}."""
    rows = []
    if not isinstance(obj, dict) or not isinstance(obj.get("data"), list):
        return rows
    for cells in obj["data"]:
        if not isinstance(cells, list) or len(cells) < 7:
            continue
        attrs = _attrs(cells[3]) if len(cells) > 3 else {}
        photo = attrs.get("src", "")
        party_attrs = _attrs(cells[0]) if len(cells) > 0 else {}
        dapil_raw = _clean(cells[1]) if len(cells) > 1 else ""
        nomor_raw = _clean(cells[2]) if len(cells) > 2 else ""
        m = re.search(r"\d+", nomor_raw.replace(",", ""))
        nomor = m.group(0) if m else nomor_raw
        m = re.search(r"(?:Dapil|DPD|Kabupaten|Kota)?\s*(.+)$", dapil_raw)
        dapil = m.group(1).strip() if m else dapil_raw
        rows.append({
            "partai": _clean(cells[0]),
            "partai_logo": party_attrs.get("src", ""),
            "dapil": dapil,
            "nomor_urut": nomor,
            "foto": photo,
            "nama": _clean(cells[4]) if len(cells) > 4 else "",
            "jenis_kelamin": _clean(cells[5]) if len(cells) > 5 else "",
            "alamat": _clean(cells[6]) if len(cells) > 6 else "",
            "tanggapan": _clean(cells[7]) if len(cells) > 7 else "",
        })
    return rows


def dapil_options(fetcher: Fetcher, jenis: str) -> list[dict]:
    ep = CALEG[jenis]
    url = f"{BASE}/{ep['base']}/{ep['opt']}"
    fetcher.save_raw(url, f"data/raw/infopemilu/caleg/{jenis}/_dapil_options.json",
                     source="infopemilu-caleg", jenis=jenis, level="dapil")
    body = open(f"data/raw/infopemilu/caleg/{jenis}/_dapil_options.json", encoding="utf-8").read()
    return json.loads(body).get("data", [])


def fetch_dapil(fetcher: Fetcher, state: State, jenis: str, dapil: dict,
                photos: bool) -> dict:
    ep = CALEG[jenis]
    kode = str(dapil[ep["param"]])
    url = f"{BASE}/{ep['base']}/{ep['cand']}?{ep['param']}={kode}"
    dest = f"data/raw/infopemilu/caleg/{jenis}/dapil/{kode}.json"
    fetcher.save_raw(url, dest, source="infopemilu-caleg", jenis=jenis, level="dapil")
    try:
        obj = json.loads(open(dest, encoding="utf-8").read())
    except Exception:
        return {"kode": kode, "ok": False, "n": 0, "photos_ok": 0, "photos_failed": 0}
    rows = parse_caleg_rows(obj)
    counters = {"kode": kode, "ok": True, "n": len(rows), "photos_ok": 0, "photos_failed": 0}
    if photos and rows:
        os.makedirs(f"data/raw/infopemilu/photos/{jenis}/{kode}", exist_ok=True)
        for i, r in enumerate(rows):
            for field, prefix in (("foto", "caleg"), ("partai_logo", "party")):
                img = r.get(field) or ""
                if not img or not img.startswith("http"):
                    continue
                ext = img.rsplit(".", 1)[-1].lower() if "." in img else "jpg"
                ext = ext if re.fullmatch(r"[a-z0-9]{2,5}", ext) else "jpg"
                idest = f"data/raw/infopemilu/photos/{jenis}/{kode}/{prefix}_{i:03d}.{ext}"
                try:
                    fetcher.save_raw(img, idest, source="infopemilu-photos", jenis=jenis, level="dapil")
                    counters["photos_ok"] += 1
                except Exception as e:
                    counters["photos_failed"] += 1
                    print(f"[photo:{jenis}] FAIL {img}: {e}")
    return counters


def scrape(fetcher: Fetcher, state: State, jenis: str, provinsi: list[str] | None = None,
           limit: int | None = None, photos: bool = False) -> dict:
    ep = CALEG[jenis]
    dapils = dapil_options(fetcher, jenis)
    if provinsi:
        dapils = [d for d in dapils if str(d.get(ep["param"], "")).startswith(tuple(provinsi))]
    dapils.sort(key=lambda d: str(d.get(ep["param"], "")))
    if limit:
        dapils = dapils[:limit]
    print(f"[infocand:{jenis}] {len(dapils)} dapils")
    counters = {"dapils": 0, "ok": 0, "failed": 0, "caleg": 0, "photos_ok": 0, "photos_failed": 0}
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(fetch_dapil, fetcher, state, jenis, d, photos): d for d in dapils}
        for fut in as_completed(futs):
            d = futs[fut]
            try:
                c = fut.result()
                counters["dapils"] += 1
                counters["ok"] += 1 if c["ok"] else 0
                counters["failed"] += 0 if c["ok"] else 1
                counters["caleg"] += c["n"]
                counters["photos_ok"] += c["photos_ok"]
                counters["photos_failed"] += c["photos_failed"]
            except Exception as e:
                counters["failed"] += 1
                print(f"[infocand:{jenis}] FAIL {d.get(ep['param'])}: {e}")
    print(f"[infocand:{jenis}] {counters}")
    return counters


def collect_caleg_rows(raw_root: str) -> list[dict]:
    """Flatten all downloaded infopemilu caleg JSON into tidy rows."""
    rows: list[dict] = []
    caleg_root = os.path.join(raw_root, "infopemilu", "caleg")
    if not os.path.isdir(caleg_root):
        return rows
    for jenis in sorted(os.listdir(caleg_root)):
        jdir = os.path.join(caleg_root, jenis, "dapil")
        if not os.path.isdir(jdir):
            continue
        for fname in sorted(os.listdir(jdir)):
            if not fname.endswith(".json") or fname == "_dapil_options.json":
                continue
            kode = fname[:-5]
            path = os.path.join(jdir, fname)
            try:
                obj = json.loads(open(path, encoding="utf-8").read())
            except Exception as e:
                print(f"[infocand-export] skip {path}: {e}")
                continue
            meta = CALEG.get(jenis, {})
            for r in parse_caleg_rows(obj):
                rows.append({
                    "jenis": jenis,
                    "election_type_id": meta.get("label_id", jenis),
                    "election_type_en": meta.get("label_en", jenis),
                    "dapil_kode": kode,
                    "dapil_nama": r.get("dapil", ""),
                    "nomor_urut": r.get("nomor_urut", ""),
                    "partai": r.get("partai", ""),
                    "partai_logo": r.get("partai_logo", ""),
                    "nama": r.get("nama", ""),
                    "jenis_kelamin": r.get("jenis_kelamin", ""),
                    "alamat": r.get("alamat", ""),
                    "foto": r.get("foto", ""),
                    "tanggapan": r.get("tanggapan", ""),
                    "source_file": os.path.relpath(path, raw_root),
                })
    return rows


def export_caleg(raw_root: str, out_dir: str, formats: list[str]) -> dict[str, str]:
    rows = collect_caleg_rows(raw_root)
    written = {}
    for fmt in formats:
        fmt = fmt.lower()
        path = os.path.join(out_dir, f"infopemilu_caleg.{fmt}")
        if fmt == "csv":
            write_csv(rows, path)
        elif fmt == "jsonl":
            write_jsonl(rows, path)
        elif fmt == "xml":
            write_xml(rows, path, root_tag="caleg_pemilu2024")
        elif fmt == "xlsx":
            write_xlsx(rows, path)
        else:
            raise ValueError(f"unknown format {fmt!r}")
        written[fmt] = f"{path} ({len(rows)} rows)"
        print(f"[infocand-export:{fmt}] {path} ({len(rows)} rows)")
    return written

