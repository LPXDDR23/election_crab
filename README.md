# Pemilu 2024 Bot — Indonesia 2024 Election Data Scraper

Raw-first scraper and recovery toolkit for **Pemilu 2024** (Presiden/Wapres, DPR RI, DPD, DPRD Provinsi, DPRD Kab/Kota).  
Everything downloaded is saved **byte-for-byte** under `data/raw/` first; flattened CSV, Parquet, XML, and XLSX outputs are written to `data/processed/`.

## Project Structure

```text
BOTSandbox/
├── bot.py                  # Main CLI entry point (python bot.py <command>)
├── pemilu2024_bot/         # Core scraper package (stdlib-only core)
│   ├── cli.py              # CLI commands: probe, wilayah, scrape, kawal, archive, infocand, crawl, arcgis, export, status
│   ├── config.py           # Election codes, portal URLs, hierarchy levels
│   ├── http.py             # HTTP fetcher with retry/backoff + SQLite manifest (data/state.db)
│   ├── kawal.py            # KawalPemilu 2024 Firestore REST scraper (per-TPS Presidential + C1 photos)
│   ├── sirekap.py          # SIREKAP (sirekap-obj-data.kpu.go.id) scraper
│   ├── archive.py          # Wayback Machine CDX recovery for SIREKAP
│   ├── infocand.py         # infopemilu.kpu.go.id candidate (caleg) scraper
│   ├── crawl.py            # Generic portal crawler & ArcGIS REST walker
│   └── export.py           # Flatten raw JSON into CSV/XML/XLSX/JSONL
├── scripts/                # Standalone recovery & utility scripts
│   ├── download_kpu_pdfs.py# Download all 81 official KPU Decision No. 360/2024 recap PDFs
│   ├── export_duckdb.py    # Export SIREKAP DuckDB mirror -> CSV & Parquet
│   ├── inspect_duckdb.py   # Print DuckDB table schemas & sample rows
│   ├── archive_all.sh      # Per-province Wayback recovery loop (WSL)
│   └── probes/             # Endpoint/API discovery scripts (probe.py .. probe19.py)
├── data/
│   ├── raw/                # Byte-for-byte downloads (kpu_pdf/, kawalpemilu/, mirrors/, infopemilu/, wilayah/, hhcw/)
│   ├── processed/          # Flattened analysis-ready files (CSV, Parquet, XML, XLSX)
│   └── state.db            # SQLite download manifest for resume support
├── tests/                  # Offline unit tests (python -m unittest discover -s tests -v)
├── DATA_GUIDE.md           # Detailed guide to every file/folder in data/ and how to open them
└── requirements.txt        # Optional dependencies (openpyxl for xlsx, duckdb for mirror export)
```

## Source Status (Verified Dec 2026)

| Source | Status | Coverage |
|---|---|---|
| `jdih.kpu.go.id` (KPU Decision 360/2024) | **Alive** | Official national/provincial/kabko recap PDFs (Presiden, DPR, DPD, DPRD) |
| `terryds/pemilu-2024-scraper` (GitHub) | **Alive** | SIREKAP 11 Mar 2024 DuckDB snapshot (823,378 TPS Presidential + C1 URLs) |
| `kawalpemilu.org` (Firestore `kp24-fd486`) | **Alive** (rate-limited on bulk) | Per-TPS Presidential votes + C1 photos (use `--workers 2..4` to avoid HTTP 429) |
| `infopemilu.kpu.go.id` | **Alive** | Candidate lists (caleg) for DPR, DPD, DPRD |
| `sirekap-obj-data.kpu.go.id` / `pemilu2024.kpu.go.id` | **Offline** | DNS points to `offline.specialcdnstatus.com` (`169.254.254.254`) |
| `satupetadata.kpu.go.id` | **Dead** | Closes connections (`ERR_EMPTY_RESPONSE`) |
| `pemilu2024.datapemilu.id` | **Login wall** | Returns login page without session |
| `web.archive.org` (Wayback) | **Sparse / slow** | Partial SIREKAP JSON captures; CDX prefix queries often time out |

## Quick Usage

```bash
# Check download manifest summary
python bot.py status

# Download official KPU 360/2024 recap PDFs (81 files)
python scripts/download_kpu_pdfs.py

# Export SIREKAP DuckDB mirror to CSV & Parquet
python scripts/export_duckdb.py

# Scrape KawalPemilu for a single province (low concurrency to avoid 429)
python bot.py kawal --provinsi 31 --levels provinsi,kabko,kecamatan,kelurahan --workers 4 --images

# Run offline unit tests
python -m unittest discover -s tests -v
```

See [DATA_GUIDE.md](DATA_GUIDE.md) for a full breakdown of every file in `data/` and how to open each format.
