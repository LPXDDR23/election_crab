"""CLI: python3 bot.py <command> [options]  (see --help per command)."""
from __future__ import annotations

import argparse
import os
import sys

from . import archive, config, crawl, export, infocand, kawal, sirekap
from .http import Fetcher, State


def resolve_jenis(spec: str) -> list[tuple[str, str]]:
    """'all' | election key | sirekap code -> [(key, code), ...] (code may
    still be a candidate; caller discovers the live one)."""
    if spec == "all":
        return [(k, v["codes"][0]) for k, v in config.ELECTION_TYPES.items()]
    if spec in config.ELECTION_TYPES:
        return [(spec, config.ELECTION_TYPES[spec]["codes"][0])]
    for k, v in config.ELECTION_TYPES.items():
        if spec in v["codes"]:
            return [(k, spec)]
    raise SystemExit(f"unknown --jenis {spec!r}; choices: all, "
                     f"{', '.join(config.ELECTION_TYPES)}")


def _csv_list(s: str) -> list[str]:
    return [x.strip() for x in (s or "").split(",") if x.strip()]


def _fetcher(args) -> tuple[State, Fetcher, str]:
    raw_dir = os.path.join(args.data_dir, "raw")
    state = State(os.path.join(args.data_dir, "state.db"))
    fetcher = Fetcher(state=state, timeout=args.timeout, retries=args.retries,
                      delay=args.delay, referer=config.PEMILU2024 + "/")
    return state, fetcher, raw_dir


def _live_code(fetcher: Fetcher, key: str, fallback: str) -> str:
    # fail fast: a dead origin must not cost 3x30s per candidate
    probe_f = Fetcher(timeout=8.0, retries=1, delay=0,
                      referer=config.PEMILU2024 + "/")
    code = sirekap.discover_jenis_code(probe_f, key)
    if code:
        print(f"[probe] {key}: live code = {code}")
        return code
    print(f"[probe] {key}: no candidate answered; using {fallback} anyway")
    return fallback


def cmd_probe(args) -> int:
    _state, _f, _raw = _fetcher(args)
    fetcher = Fetcher(timeout=8.0, retries=1, delay=0,
                      referer=config.PEMILU2024 + "/")
    print("== SIREKAP wilayah roots ==")
    for key, v in config.ELECTION_TYPES.items():
        for cand in v["codes"]:
            url = sirekap.wilayah_children_url(cand, "")
            try:
                body, status = fetcher.fetch(url)
                print(f"OK {status} {len(body)}B {key} code={cand}: "
                      f"{body[:160]!r}")
            except Exception as e:
                print(f"FAIL {key} code={cand}: {e}")
    print("\n== SIREKAP hhcw national candidates (ppwp) ==")
    for url in [f"{config.SIREKAP_OBJ}/pemilu/hhcw/ppwp.json",
                f"{config.SIREKAP_OBJ}/pemilu/hhcw/ppwp/0.json"]:
        try:
            body, status = fetcher.fetch(url)
            print(f"OK {status} {len(body)}B {url}: {body[:200]!r}")
        except Exception as e:
            print(f"FAIL {url}: {e}")
    print("\n== Portals ==")
    for name, seeds in config.PORTAL_SEEDS.items():
        for url in seeds[:1]:
            try:
                body, status = fetcher.fetch(url)
                print(f"OK {status} {len(body)}B {name}: {url}")
            except Exception as e:
                print(f"FAIL {name} {url}: {e}")
    return 0


def cmd_wilayah(args) -> int:
    _state, fetcher, raw_dir = _fetcher(args)
    for key, fallback in resolve_jenis(args.jenis):
        code = _live_code(fetcher, key, fallback)
        nodes = sirekap.walk_wilayah(
            fetcher, raw_dir, code, max_level=args.to_level,
            provinsi_filter=_csv_list(args.provinsi) or None,
            limit=args.limit)
        idx = sirekap.save_wilayah_index(raw_dir, code, nodes)
        print(f"[wilayah:{code}] index -> {idx} ({len(nodes)} nodes)")
    return 0


def cmd_scrape(args) -> int:
    _state, fetcher, raw_dir = _fetcher(args)
    levels = [l for l in _csv_list(args.levels) if l in config.LEVEL_NAMES]
    if not levels:
        raise SystemExit(f"--levels must be subset of {config.LEVEL_NAMES}")
    non_national = [l for l in levels if l != "nasional"]
    walk_to = non_national[-1] if non_national else "provinsi"
    for key, fallback in resolve_jenis(args.jenis):
        code = _live_code(fetcher, key, fallback)
        nodes = sirekap.walk_wilayah(
            fetcher, raw_dir, code, max_level=walk_to,
            provinsi_filter=_csv_list(args.provinsi) or None,
            limit=args.limit)
        sirekap.save_wilayah_index(raw_dir, code, nodes)
        for tree in _csv_list(args.trees) or ["hhcw"]:
            sirekap.scrape_hhcw(fetcher, raw_dir, code, nodes, levels,
                                images=args.images, limit=args.limit,
                                provinsi_filter=_csv_list(args.provinsi) or None,
                                tree=tree)
    return 0


def cmd_infocand(args) -> int:
    _state, fetcher, raw_dir = _fetcher(args)
    out_dir = os.path.join(args.data_dir, "processed")
    for jenis in _csv_list(args.jenis) if args.jenis != "all" else list(CALEG):
        if jenis not in CALEG:
            raise SystemExit(f"--jenis {jenis!r} not in {list(CALEG)}")
        infocand.scrape(
            fetcher, _state, jenis,
            provinsi=_csv_list(args.provinsi) or None,
            limit=args.limit or None, photos=args.photos)
    if args.export:
        infocand.export_caleg(raw_dir, out_dir, _csv_list(args.export))
    return 0


def cmd_archive(args) -> int:
    _state, fetcher, raw_dir = _fetcher(args)
    codes = []
    for key, fallback in resolve_jenis(args.jenis):
        # origin is offline (see README): use the confirmed first candidate;
        # --code overrides it (e.g. a code variant for your scope).
        codes.append(args.code or fallback)
    archive.run_archive(fetcher, raw_dir, codes, _csv_list(args.scope),
                        provinsi=_csv_list(args.provinsi) or None,
                        trees=_csv_list(args.trees) or ["hhcw"],
                        images=args.images, limit=args.limit,
                        frm=args.frm, to=args.to)
    for code in codes:
        idx = sirekap.build_wilayah_index(raw_dir, code)
        print(f"[archive] wilayah index -> {idx}")
    return 0


def cmd_crawl(args) -> int:
    _state, fetcher, raw_dir = _fetcher(args)
    seeds = list(config.PORTAL_SEEDS[args.source])
    if args.seed:
        seeds.append(args.seed)
    crawl.crawl_portal(fetcher, raw_dir, args.source, seeds,
                       max_pages=args.max_pages, max_depth=args.depth)
    return 0


def cmd_arcgis(args) -> int:
    _state, fetcher, raw_dir = _fetcher(args)
    crawl.crawl_arcgis(fetcher, raw_dir, args.base_url,
                       page_size=args.page_size)
    return 0


CALEG = infocand.CALEG  # used by cmd_infocand above


def cmd_export(args) -> int:
    raw_dir = os.path.join(args.data_dir, "raw")
    out_dir = os.path.join(args.data_dir, "processed")
    layouts = ["wide", "long"] if args.layout == "both" else [args.layout]
    for layout in layouts:
        export.export_all(raw_dir, out_dir, _csv_list(args.format), layout)
    return 0


def cmd_status(args) -> int:
    state = State(os.path.join(args.data_dir, "state.db"))
    rows = state.stats()
    state.close()
    if not rows:
        print("empty (no downloads yet)")
    for source, jenis, level, status, n, nbytes in rows:
        print(f"{source or '-':22} {jenis or '-':8} {level or '-':12} "
              f"{status:7} files={n:<8} bytes={nbytes}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="bot.py", description="Indonesia Pemilu 2024 raw-data bot "
        "(SIREKAP JSON + C-form images + portal docs). All output is raw "
        "first, under <data-dir>/raw, resumable via SQLite state.")
    p.add_argument("--data-dir", default="data")
    p.add_argument("--timeout", type=float, default=30.0)
    p.add_argument("--retries", type=int, default=3)
    p.add_argument("--delay", type=float, default=0.35,
                   help="polite delay seconds between requests")
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(sp):
        sp.add_argument("--jenis", default="all",
                        help="all | presiden | dpr | dprd_prov | dprd_kabko "
                             "| dpd | ppwp|pprp|pprd1|pprd2")
        sp.add_argument("--provinsi", default="",
                        help="comma list of province kode prefixes, e.g. 11,31")
        sp.add_argument("--limit", type=int, default=0,
                        help="max areas per level (0 = unlimited); smoke tests")

    sp = sub.add_parser("probe", help="check live codes/endpoints/portals")
    sp.set_defaults(fn=cmd_probe)

    sp = sub.add_parser("wilayah", help="download wilayah tree only")
    common(sp)
    sp.add_argument("--to-level", default="kelurahan",
                    choices=[l for l in config.LEVEL_NAMES if l != "nasional"])
    sp.set_defaults(fn=cmd_wilayah)

    sp = sub.add_parser("scrape", help="raw vote JSON (+ optional C-form images)")
    common(sp)
    sp.add_argument("--levels", default="nasional,provinsi,kabko,kecamatan",
                    help=f"comma list from {config.LEVEL_NAMES} "
                         "(kelurahan/tps = per-village/per-TPS, very large)")
    sp.add_argument("--trees", default="hhcw",
                    help="comma list: hhcw (per-TPS counts), hr (rekapitulasi)")
    sp.add_argument("--images", action="store_true",
                    help="also download scanned C-form images (TPS level)")
    sp.add_argument("--force", action="store_true",
                    help="re-download even if state says ok (currently: new "
                         "fetches still skip ok files in state)")
    sp.set_defaults(fn=cmd_scrape)

    sp = sub.add_parser(
        "archive", help="recover SIREKAP raw files from web.archive.org "
                        "(origin offline; latest capture per URL)")
    common(sp)
    sp.add_argument("--code", default="",
                    help="force sirekap code (default: first candidate)")
    sp.add_argument("--scope", default="wilayah,hhcw",
                    help="comma list: wilayah,hhcw,hr,images,all")
    sp.add_argument("--trees", default="hhcw,hr",
                    help="trees to pull when scope includes hhcw/hr")
    sp.add_argument("--images", action="store_true",
                    help="also resolve+download C-form images from TPS JSONs")
    sp.add_argument("--frm", default="20240201")
    sp.add_argument("--to", default="20251231")
    sp.set_defaults(fn=cmd_archive)

    sp = sub.add_parser("crawl", help="raw-crawl a portal (pages + linked docs)")
    sp.add_argument("--source", required=True, choices=list(config.PORTAL_SEEDS))
    sp.add_argument("--seed", default="", help="extra seed URL on same portal")
    sp.add_argument("--max-pages", type=int, default=200)
    sp.add_argument("--depth", type=int, default=4)
    sp.set_defaults(fn=cmd_crawl)

    sp = sub.add_parser(
        "infocand", help="live infopemilu legislative candidate lists (DPR, "
                         "DPRD prov/kabko, DPD) with photos — RAW, works now")
    sp.add_argument("--jenis", default="all",
                    help="all | dpr | dprd_prov | dprd_kabko | dpd")
    sp.add_argument("--provinsi", default="",
                    help="comma list of dapil kode prefixes, e.g. 11,31")
    sp.add_argument("--limit", type=int, default=0,
                    help="max dapils (0 = unlimited)")
    sp.add_argument("--photos", action="store_true",
                    help="download caleg + party photo images")
    sp.add_argument("--export", default="",
                    help="after scraping, also export caleg sheets: comma list "
                         "csv,xml,xlsx,jsonl")
    sp.set_defaults(fn=cmd_infocand)

    sp = sub.add_parser("arcgis", help="Satu Metadata ArcGIS REST harvest")
    sp.add_argument("--base-url", default=config.SATU_METADATA)
    sp.add_argument("--page-size", type=int, default=1000)
    sp.set_defaults(fn=cmd_arcgis)

    sp = sub.add_parser("export", help="raw JSON -> csv/jsonl/xml/xlsx sheets")
    sp.add_argument("--format", default="csv",
                    help="comma list: csv,jsonl,xml,xlsx")
    sp.add_argument("--layout", default="wide", choices=["wide", "long", "both"])
    sp.set_defaults(fn=cmd_export)

    sp = sub.add_parser("kawal", help="KawalPemilu Presidential raw votes per TPS (Firestore REST) + C1 images")
    sp.add_argument("--levels", default="nasional,provinsi,kabko,kecamatan,kelurahan")
    sp.add_argument("--provinsi", default="", help="comma list of 2-digit province codes")
    sp.add_argument("--workers", type=int, default=16)
    sp.add_argument("--limit", type=int, default=0)
    sp.add_argument("--images", action="store_true", help="download C1 photos")
    sp.set_defaults(fn=lambda a: (kawal.run(a), 0)[1])

    sp = sub.add_parser("status", help="download manifest summary")
    sp.set_defaults(fn=cmd_status)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    args.limit = getattr(args, "limit", 0) or None
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
