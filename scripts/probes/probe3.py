#!/usr/bin/env python3
"""Probe KawalPemilu Firebase RTDB (kp24-fd486) for real raw count data."""
import json, urllib.request, urllib.error

UA = {"User-Agent": "Mozilla/5.0", "Accept": "*/*"}
BASE = "https://kp24-fd486-default-rtdb.asia-southeast1.firebasedatabase.app"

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

paths = [
    ".json",                      # root
    "/pilpres.json",
    "/presiden.json",
    "/pilpres/0.json",
    "/pilpres/11.json",
    "/pilpres/11/1101.json",
    "/pilpres/kandidat.json",
    "/pilpres/calon.json",
    "/dpr.json",
    "/dpd.json",
    "/dprd.json",
    "/dprd-prov.json",
    "/dprd-kab.json",
]
for p in paths:
    get(BASE + p)
