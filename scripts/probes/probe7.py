#!/usr/bin/env python3
"""Probe infopemilu candidate AJAX for all legislative types + presidential peserta."""
import json, urllib.request, urllib.error

UA = {"User-Agent": "Mozilla/5.0", "Accept": "application/json, text/javascript, */*",
      "Referer": "https://infopemilu.kpu.go.id/"}

def get(url, n=1200):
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

types = [
    ("DPR",   "Dcs_dpr",   "GetDapilOptions_dprri", "Dcs_dpr"),
    ("DPD",   "Dcs_dpd",   "GetDapilOptions_dpd",   "Dcs_dpd"),
    ("DPRDp", "Dcs_dprprov", "GetDapilOptions_dprprov", "Dcs_dprprov"),
    ("DPRDk", "Dcs_dprd",   "GetDapilOptions_dprd",   "Dcs_dprd"),
]

for label, base, opt_ep, cand_ep in types:
    print(f"\n##### {label} #####")
    body = get(f"https://infopemilu.kpu.go.id/Pemilu/{base}/{opt_ep}")
    dapils = []
    if body:
        try:
            dapils = json.loads(body).get("data", [])
            print(f"  dapils: {len(dapils)}, first: {dapils[0] if dapils else None}")
        except Exception as e:
            print("  parse err", e)
    if dapils:
        code = dapils[0].get("kode_dapil")
        print(f"  candidates {cand_ep}?kode_dapil={code}:")
        get(f"https://infopemilu.kpu.go.id/Pemilu/{base}/{cand_ep}?kode_dapil={code}", 1500)

print("\n##### Presidential peserta #####")
for u in ["https://infopemilu.kpu.go.id/Pemilu/Peserta_pemilu",
          "https://infopemilu.kpu.go.id/Pemilu/2024/pwp"]:
    b = get(u, 1500)
    if b:
        import re
        for m in re.finditer(r"https?://[^\"'<>]+(?:api|json|ajax)[^\"'<>]*", b):
            print("  api?", m.group(0)[:160])
