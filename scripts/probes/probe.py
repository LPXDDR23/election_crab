#!/usr/bin/env python3
"""Live-probe KPU 2024 endpoints (run inside WSL). Read-only, small requests."""
import json, urllib.request, urllib.error

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36",
      "Accept": "application/json,text/html,*/*", "Referer": "https://pemilu2024.kpu.go.id/"}

def get(url, n=700):
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            body = r.read()
            print(f"OK {r.status} {len(body)}B {r.headers.get_content_type()} {url}")
            print(body[:n].decode("utf-8", "replace").replace("\n", " ")[:n])
            return body
    except Exception as e:
        print(f"FAIL {type(e).__name__}: {e} {url}")
        return None

print("=== jenispemilu candidates: wilayah root 0.json ===")
for j in ["ppwp", "pprp", "pprd1", "pprd2", "ppdpd", "dpd", "pprpd", "pileg"]:
    get(f"https://sirekap-obj-data.kpu.go.id/wilayah/pemilu/{j}/0.json", 300)

print("\n=== hhcw aggregate guesses (ppwp) ===")
for u in [
    "https://sirekap-obj-data.kpu.go.id/pemilu/hhcw/ppwp.json",
    "https://sirekap-obj-data.kpu.go.id/pemilu/hhcw/ppwp/0.json",
    "https://sirekap-obj-data.kpu.go.id/pemilu/hhcw/ppwp/11.json",
    "https://sirekap-obj-data.kpu.go.id/pemilu/hhcw/ppwp/11/1101.json",
    "https://sirekap-obj-data.kpu.go.id/pemilu/hhcw/ppwp/11/1101/1101010.json",
    "https://sirekap-obj-data.kpu.go.id/pemilu/hhcw/ppwp/11/1101/1101010/1101010001.json",
]:
    get(u, 500)

print("\n=== portals (head) ===")
for u in ["https://pemilu2024.kpu.go.id/", "https://infopemilu.kpu.go.id/",
          "https://satupetadata.kpu.go.id/hasil_perhitungan",
          "https://pemilu2024.datapemilu.id/"]:
    get(u, 600)
