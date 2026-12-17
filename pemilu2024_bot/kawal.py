"""KawalPemilu 2024 scraper (Presidential, REAL per-TPS vote counts + C1 photos).

kawalpemilu.org reads Cloud Firestore project `kp24-fd486` anonymously
(no Firebase Auth, no token): document `/h/i{id}` for every region id.
The same documents are readable through the public Firestore REST API,
so no browser session is needed:

  GET https://firestore.googleapis.com/v1/projects/kp24-fd486/databases/(default)/documents/h/i{id}

id = ""(national) | 2 digits (prov) | 4 (kab/kota) | 6 (kec) | 10 (kel/desa)
Village docs hold every TPS (name = TPS number) with pas1/pas2/pas3, dpt,
KPU-sourced and crowd-uploaded entries and C1 photo URLs.
Region list: https://kawalpemilu.org/assets/tps2.json
"""
from __future__ import annotations

import csv
import gzip
import json
import os
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

FS = ("https://firestore.googleapis.com/v1/projects/kp24-fd486/"
      "databases/(default)/documents/h/i")
TPS2 = "https://kawalpemilu.org/assets/tps2.json"
HDR = {"User-Agent": "Mozilla/5.0", "Origin": "https://kawalpemilu.org",
       "Referer": "https://kawalpemilu.org/", "Accept-Encoding": "gzip"}
LEVEL_LEN = {"nasional": 0, "provinsi": 2, "kabko": 4, "kecamatan": 6,
             "kelurahan": 10}


def _get(url: str, tries: int = 5):
    last = None
    for i in range(tries):
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers=HDR), timeout=60)
            b = r.read()
            if r.headers.get("Content-Encoding") == "gzip":
                b = gzip.decompress(b)
            return 200, b
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return 404, b""
            last = e
        except Exception as e:  # noqa: BLE001
            last = e
        time.sleep(min(30, 1.5 ** i))
    raise RuntimeError(f"{url}: {last}")


def decode(v):
    """Firestore REST typed value -> plain python."""
    if not isinstance(v, dict):
        return v
    if "mapValue" in v:
        return {k: decode(x) for k, x in v["mapValue"].get("fields", {}).items()}
    if "arrayValue" in v:
        return [decode(x) for x in v["arrayValue"].get("values", [])]
    if "integerValue" in v:
        return int(v["integerValue"])
    if "doubleValue" in v:
        return v["doubleValue"]
    for k in ("stringValue", "booleanValue", "timestampValue", "nullValue"):
        if k in v:
            return v[k]
    return None


def load_regions(raw_dir: str):
    d = os.path.join(raw_dir, "kawalpemilu")
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, "tps2.json")
    if not os.path.exists(p):
        _, b = _get(TPS2)
        open(p, "wb").write(b)
    j = json.load(open(p, encoding="utf-8"))
    return j["id2name"], j["tps"]


def select_ids(id2name, level, provs):
    n = LEVEL_LEN[level]
    ids = [i for i in id2name if len(i) == n and i.isdigit()]
    if level == "nasional":
        ids = [""]
    if provs:
        ids = [i for i in ids if i[:2] in provs]
    return sorted(ids)


def fetch_docs(raw_dir, level, ids, workers=16, limit=0, log=print):
    out_dir = os.path.join(raw_dir, "kawalpemilu", level)
    os.makedirs(out_dir, exist_ok=True)
    todo = [i for i in ids if not os.path.exists(os.path.join(out_dir, (i or "root") + ".json"))]
    if limit:
        todo = todo[:limit]
    log(f"[kawal:{level}] {len(ids)} ids, {len(todo)} to fetch")
    ok = fail = 0

    def one(i):
        st, b = _get(FS + i)
        if st == 200:
            open(os.path.join(out_dir, (i or "root") + ".json"), "wb").write(b)
        return i, st

    with ThreadPoolExecutor(workers) as ex:
        futs = [ex.submit(one, i) for i in todo]
        for n, f in enumerate(as_completed(futs), 1):
            try:
                _, st = f.result()
                ok += st == 200
                fail += st != 200
            except Exception as e:  # noqa: BLE001
                fail += 1
                log(f"  fail {e}")
            if n % 500 == 0:
                log(f"  {n}/{len(todo)} ok={ok} fail={fail}")
    log(f"[kawal:{level}] done ok={ok} fail={fail}")
    return ok, fail


def _entry_row(base, e):
    row = dict(base)
    for k in ("pas1", "pas2", "pas3", "dpt", "updateTs", "ouid", "uid",
              "totalTps", "totalKpuTps", "totalCompletedTps", "totalPendingTps",
              "totalErrorTps", "totalLaporTps"):
        row[k] = e.get(k, "")
    up = e.get("uploadedPhoto") or {}
    row["photoUrl"] = up.get("photoUrl", "")
    row["imageId"] = up.get("imageId", "")
    sb = up.get("samBot") or {}
    row["transformedUrl"] = sb.get("transformedUrl", "")
    nn = sb.get("neuralNumbers") or {}
    row["ocr_anies"], row["ocr_prabowo"], row["ocr_ganjar"] = (
        nn.get("anies", ""), nn.get("prabowo", ""), nn.get("ganjar", ""))
    row["ocr_confidence"] = nn.get("confidence", "")
    return row


def export(raw_dir, out_dir, log=print):
    """Flatten downloaded docs -> kawalpemilu_agregat.csv (all levels) and
    kawalpemilu_tps.csv (one row per TPS entry, with C1 photo URLs)."""
    os.makedirs(out_dir, exist_ok=True)
    root = os.path.join(raw_dir, "kawalpemilu")
    agg_rows, tps_rows = [], []
    for level in LEVEL_LEN:
        d = os.path.join(root, level)
        if not os.path.isdir(d):
            continue
        for fn in sorted(os.listdir(d)):
            doc = json.load(open(os.path.join(d, fn), encoding="utf-8"))
            f = {k: decode(v) for k, v in doc.get("fields", {}).items()}
            did = f.get("id", "")
            names = f.get("names") or []
            base = {"level": level, "id": did, "path": " > ".join(names)}
            for child, entries in (f.get("aggregated") or {}).items():
                for e in entries or []:
                    if level == "kelurahan":
                        r = _entry_row({**base, "tps": child}, e)
                        tps_rows.append(r)
                    else:
                        agg_rows.append(_entry_row({**base, "child": child}, e))
    for name, rows in (("kawalpemilu_agregat", agg_rows), ("kawalpemilu_tps", tps_rows)):
        if not rows:
            continue
        cols = []
        for r in rows:
            for k in r:
                if k not in cols:
                    cols.append(k)
        p = os.path.join(out_dir, name + ".csv")
        with open(p, "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.DictWriter(fh, fieldnames=cols)
            w.writeheader()
            w.writerows(rows)
        log(f"wrote {p} ({len(rows)} rows)")
    return len(agg_rows), len(tps_rows)


def download_images(raw_dir, workers=8, limit=0, log=print):
    """Download C1 photos referenced in village docs (=s1280 originals)."""
    root = os.path.join(raw_dir, "kawalpemilu")
    d = os.path.join(root, "kelurahan")
    img_dir = os.path.join(root, "c1_images")
    os.makedirs(img_dir, exist_ok=True)
    jobs = []
    if os.path.isdir(d):
        for fn in sorted(os.listdir(d)):
            doc = json.load(open(os.path.join(d, fn), encoding="utf-8"))
            f = {k: decode(v) for k, v in doc.get("fields", {}).items()}
            for tps, entries in (f.get("aggregated") or {}).items():
                for e in entries or []:
                    up = e.get("uploadedPhoto") or {}
                    url = up.get("photoUrl")
                    if url and up.get("imageId"):
                        tu = ((up.get("samBot") or {}).get("transformedUrl")) or ""
                        jobs.append((f.get("id"), tps, up["imageId"], url.replace("http://", "https://") + "=s1280"
                                     if "=s" not in url else url, tu))
    jobs = [j for j in jobs if not any(os.path.exists(os.path.join(img_dir, f"{j[0]}_{j[1]}_{j[2]}.{x}")) for x in ("jpg", "webp"))]
    if limit:
        jobs = jobs[:limit]
    log(f"[kawal:images] {len(jobs)} to download")

    def one(j):
        for url, ext in ((j[3], "jpg"), (j[4], "webp")):
            if not url:
                continue
            try:
                st, b = _get(url, tries=2)
            except Exception:  # noqa: BLE001  (403 = photo no longer served)
                continue
            if st == 200:
                open(os.path.join(img_dir, f"{j[0]}_{j[1]}_{j[2]}.{ext}"), "wb").write(b)
                return 200
        return 0

    ok = 0
    with ThreadPoolExecutor(workers) as ex:
        for n, st in enumerate(ex.map(one, jobs), 1):
            ok += st == 200
            if n % 200 == 0:
                log(f"  {n}/{len(jobs)} ok={ok}")
    log(f"[kawal:images] ok={ok}/{len(jobs)}")


def run(args, log=print):
    raw_dir = os.path.join(args.data_dir, "raw")
    id2name, _ = load_regions(raw_dir)
    provs = set(p.strip() for p in args.provinsi.split(",") if p.strip()) if args.provinsi else None
    levels = [x.strip() for x in args.levels.split(",")]
    for lv in levels:
        fetch_docs(raw_dir, lv, select_ids(id2name, lv, provs), args.workers, args.limit, log)
    if args.images:
        download_images(raw_dir, max(2, args.workers // 2), args.limit, log)
    export(raw_dir, os.path.join(args.data_dir, "processed"), log)
