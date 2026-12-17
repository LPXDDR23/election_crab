"""Election-type codes, portal URLs and level definitions for Pemilu 2024.

SIREKAP static-object host (sirekap-obj-data.kpu.go.id) serves one JSON tree
per election type. `code` is the path segment used there; `slug` is the
human route on pemilu2024.kpu.go.id. DPD's code is confirmed at runtime by
probing candidates (see sirekap.discover_jenis_code) because KPU has used
more than one spelling across mirrors.
"""
from __future__ import annotations

SIREKAP_OBJ = "https://sirekap-obj-data.kpu.go.id"
PEMILU2024 = "https://pemilu2024.kpu.go.id"
INFOP_EMILU = "https://infopemilu.kpu.go.id"
DATA_PEMILU = "https://pemilu2024.datapemilu.id"
SATU_METADATA = "https://satupetadata.kpu.go.id"
SATU_HASIL_PERHITUNGAN = SATU_METADATA + "/hasil_perhitungan"

# key -> code candidates (first that answers 200 on wilayah/.../0.json wins),
#       slug, indonesian + english labels
ELECTION_TYPES: dict[str, dict] = {
    "presiden": {  # Pemilihan Presiden & Wakil Presiden
        "codes": ["ppwp"], "slug": "pilpres",
        "label_id": "Presiden/Wakil Presiden", "label_en": "Presidential",
    },
    "dpr": {  # Dewan Perwakilan Rakyat
        "codes": ["pdpr", "pprp"], "slug": "dpr",
        "label_id": "DPR RI", "label_en": "House of Representatives",
    },
    "dprd_prov": {  # DPRD Provinsi
        "codes": ["pdprd_prov", "pprd1"], "slug": "dprd-prov",
        "label_id": "DPRD Provinsi", "label_en": "Provincial DPRD",
    },
    "dprd_kabko": {  # DPRD Kabupaten/Kota
        "codes": ["pdprd_kab", "pprd2"], "slug": "dprd-kabko",
        "label_id": "DPRD Kab/Kota", "label_en": "City/Regency DPRD",
    },
    "dpd": {  # Dewan Perwakilan Daerah
        "codes": ["dpd", "ppdpd"], "slug": "dpd",
        "label_id": "DPD", "label_en": "Regional Representative Council",
    },
}

# Administrative levels, shallow -> deep. kode_len is the digit length of the
# SIREKAP wilayah code at that level; tps is below village/urban-village.
LEVELS: list[dict] = [
    {"name": "nasional",   "kode_len": 0},
    {"name": "provinsi",   "kode_len": 2},
    {"name": "kabko",      "kode_len": 4},   # kota/kabupaten
    {"name": "kecamatan",  "kode_len": 6},   # sub-district/district
    {"name": "kelurahan",  "kode_len": 10},  # desa/kelurahan (village)
    {"name": "tps",        "kode_len": 13},
]
LEVEL_NAMES = [l["name"] for l in LEVELS]

# Portal crawl seeds: start URLs per source.
PORTAL_SEEDS: dict[str, list[str]] = {
    "infopemilu": [INFOP_EMILU + "/", INFOP_EMILU + "/Pemilu/2024"],
    "datapemilu": [DATA_PEMILU + "/",
                   DATA_PEMILU + "/hitung-suara/pilpres",
                   DATA_PEMILU + "/hitung-suara/dpr-ri",
                   DATA_PEMILU + "/hitung-suara/dprd-pro",
                   DATA_PEMILU + "/hitung-suara/dprd-kab",
                   DATA_PEMILU + "/hasil-rekapitulasi/pilpres",
                   DATA_PEMILU + "/hasil-rekapitulasi/dpr-ri",
                   DATA_PEMILU + "/hasil-rekapitulasi/dprd-pro",
                   DATA_PEMILU + "/hasil-rekapitulasi/dprd-kab",
                   DATA_PEMILU + "/hasil-rekapitulasi/dpd",
                   DATA_PEMILU + "/wilayah/pro", DATA_PEMILU + "/wilayah/kab",
                   DATA_PEMILU + "/wilayah/kec", DATA_PEMILU + "/wilayah/kel",
                   DATA_PEMILU + "/wilayah/tps"],
    "satupetadata": [SATU_HASIL_PERHITUNGAN],
    "pemilu2024": [PEMILU2024 + "/pilpres/hitung-suara"],
}

# File extensions the generic portal crawler downloads as documents/images
# (in addition to saving every HTML page it visits, raw).
DOC_EXTS = {
    "pdf", "xlsx", "xls", "ods", "csv", "tsv", "xml", "json", "geojson",
    "zip", "gz", "doc", "docx", "txt", "jpg", "jpeg", "png", "webp", "gif",
    "tif", "tiff", "shp", "dbf", "gpkg",
}
