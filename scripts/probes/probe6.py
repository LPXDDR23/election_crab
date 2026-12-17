#!/usr/bin/env python3
"""Find infopemilu candidate-list AJAX endpoints for DPD / DPRD-prov / DPRD-kabko."""
import re, urllib.request

UA = {"User-Agent": "Mozilla/5.0", "Accept": "*/*"}

def get(u, n=200000):
    req = urllib.request.Request(u, headers=UA)
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.read().decode("utf-8", "replace")

for page in ["Dpd", "Dprdprov", "Dprdkabko"]:
    url = f"https://infopemilu.kpu.go.id/Pemilu/2024/{page}/"
    print(f"\n===== {page} =====")
    try:
        h = get(url)
    except Exception as e:
        print("PAGE FAIL", e); continue
    # find links mentioning calon/dcs/dct
    links = re.findall(r'href="([^"]+)"', h)
    cand = [l for l in links if any(k in l.lower() for k in ("dcs","dct","calon","peserta"))]
    print("candidate links:", cand[:10])
    # find ajax URLs
    ajax = sorted(set(re.findall(r"url:\s*'([^']+)'", h)))
    print("ajax urls:", ajax[:10])
    # find any JSON-looking endpoint strings
    eps = sorted(set(re.findall(r"/Pemilu/[A-Za-z0-9_/=?&_-]+", h)))
    print("endpoints:", [e for e in eps if any(k in e.lower() for k in("dcs","dct","calon","ajax","json"))][:20])
