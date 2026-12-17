# Data guide — what each file is, what produced it, how to open it

All paths are under `D:\Codes\BOTSandbox\data\`.

| File / folder | Format | What it stores | Origin / system it came from | How to open |
|---|---|---|---|---|
| `raw/mirrors/terryds_pemilu2024-kpu_20240311.duckdb` | DuckDB database (binary, one file) | KPU **SIREKAP** (the official real-count information system) snapshot of 11 Mar 2024. Tables: `provinsi_data` (38), `kota_data` (643), `kecamatan_data` (7,406), `kelurahan_data` (83,860), `tps_data` (823,378), `suara_data` (per-TPS Presidential votes + C1 image URLs), `suara_detailed_view` (same joined with region names). | GitHub `terryds/pemilu-2024-scraper` release, scraped from pemilu2024.kpu.go.id (now offline) | Needs DuckDB (`pip install duckdb`) or DBeaver. Already flattened → next row. |
| `processed/sirekap_pilpres_tps_20240311.csv` / `.parquet` | CSV / Parquet | The same 823,378 TPS rows, ready for Excel/pandas. Columns: paslon01 Anies-Imin, paslon02 Prabowo-Gibran, paslon03 Ganjar-Mahfud, `suara_sah`, `suara_tidak_sah`, DPT/DPTb voter and user counts by sex, `image_urls` (SIREKAP C1 scans), province → TPS names. 180,160 TPS rows have no counts in that snapshot (not yet published on 11 Mar). | Derived from the .duckdb | Excel / any editor (CSV); pandas, DuckDB (Parquet) |
| `raw/kawalpemilu/<level>/<id>.json` | JSON (Firestore REST format) | KawalPemilu crowdsourced + KPU-sourced Presidential counts per region, with every TPS entry in village files (`kelurahan/`) | kawalpemilu.org's Firestore database `kp24-fd486`, doc `/h/i{id}` | Any text editor; flattened below |
| `processed/kawalpemilu_agregat.csv`, `kawalpemilu_tps.csv` | CSV | Aggregated counts per region / per TPS entry, C1 photo URLs, OCR numbers from KawalPemilu's "SamBot" | Derived | Excel |
| `raw/kawalpemilu/c1_images/` | JPG / WEBP | Scanned C1 vote-tally forms (the primary evidence per TPS) | Google-hosted photo URLs from the Firestore docs | Image viewer |
| `raw/kpu_pdf/` | PDF (81 files) | Official KPU **Keputusan No. 360 Tahun 2024** (20 Mar 2024) national recap: main text, abstract, L1–L4 (Presiden, DPR RI, DPD), L5.1–L5.38 (DPRD Provinsi), L6.1–L6.38 (DPRD Kab/Kota) | `jdih.kpu.go.id` | Any PDF reader |
| `raw/infopemilu/...`, `processed/infopemilu_caleg.csv/.xml` | JSON / CSV / XML | Candidate lists (DPR, DPD, DPRD) with dapil | infopemilu.kpu.go.id (legacy KPU candidate information portal) | Excel / editor |
| `raw/wilayah/…`, `raw/hhcw/…` | JSON | SIREKAP region tree and "hhcw" (hitung hasil cepat wilayah = real-count per region) trees recovered from Wayback | web.archive.org captures of sirekap-obj-data.kpu.go.id | Editor |
| `state.db` | SQLite | Bot's download manifest (URL, sha256, status) for resume | Bot internal | DB Browser for SQLite |
| `data/*.log` | text | Run logs | Bot | Editor |

## Format cheat-sheet
- **.duckdb / .db / .sqlite** = a database in one file: a program stores many tables there. Not human-readable; export to CSV/Parquet (done for the main one).
- **.parquet** = compressed columnar table (fast for big data, e.g. 823k rows).
- **JSON** = nested text; Firestore JSON wraps each value as `{"integerValue":"12"}` — the bot's exporter unwraps this.
- **C1 / "Formulir Model C.Hasil"** = the signed polling-station tally sheet; the images are the ground truth for the numbers.
