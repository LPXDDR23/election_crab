#!/usr/bin/env python3
"""Probe infopemilu live candidate-list AJAX endpoints (all legislative types)."""
import json, urllib.request, urllib.error, urllib.parse

UA = {"User-Agent": "Mozilla/5.0", "Accept": "application/json, text/javascript, */*",
      "Referer": "https://infopemilu.kpu.go.id/"}

def get(url, n=1500):
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            body = r.read()
            print(f"OK {r.status} {len(body)}B {url}")
            print(body[:n].decode("utf-8", "replace").replace("\n", " ")[:n])
            return body
    except Exception as e:
        print(f"FAIL {type(e).__name__}: {e} {url}")
        return None

# 1) DPR dapil options
print("=== DPR dapil options ===")
body = get("https://infopemilu.kpu.go.id/Pemilu/Dcs_dpr/GetDapilOptions_dprri")
dapils = []
if body:
    try:
        data = json.loads(body)
        dapils = data.get("data", [])
        print("num dapils:", len(dapils))
        for d in dapils[:5]:
            print("  ", d)
    except Exception as e:
        print("parse err", e)

# 2) DPR candidate rows for first dapil
if dapils:
    code = dapils[0].get("kode_dapil")
    print(f"\n=== DPR candidates kode_dapil={code} ===")
    get(f"https://infopemilu.kpu.go.id/Pemilu/Dcs_dpr/Dcs_dpr?kode_dapil={code}", 3000)

# 3) Try equivalents for other types
print("\n=== Equivalent endpoints for DPD / DPRD-prov / DPRD-kabko ===")
for typ, opt in [
    ("Dcs_dpd", "GetDapilOptions_dpd"),
    ("Dcs_dprdprov", "GetDapilOptions_dprdprov"),
    ("Dcs_dprdkabko", "GetDapilOptions_dprdkabko"),
    ("Dct_dpr", "GetDapilOptions_dprri"),
]:
    get(f"https://infopemilu.kpu.go.id/Pemilu/{typ}/{opt}")
