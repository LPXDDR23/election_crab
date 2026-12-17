#!/usr/bin/env python3
"""Probe KawalPemilu Cloud Firestore REST for public document access."""
import json, urllib.request, urllib.error

UA = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
PROJECT = "kp24-fd486"
BASE = f"https://firestore.googleapis.com/v1/projects/{PROJECT}/databases/(default)/documents"

def get(url, n=900):
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            body = r.read()
            print(f"OK {r.status} {len(body)}B {url}")
            print(body[:n].decode("utf-8", "replace").replace("\n", " ")[:n])
            return body
    except urllib.error.HTTPError as e:
        b = e.read()[:300]
        print(f"HTTP {e.code} {url} {b!r}")
        return None
    except Exception as e:
        print(f"FAIL {type(e).__name__}: {e} {url}")
        return None

print("=== Firestore list documents (root) ===")
get(BASE)

print("\n=== Collection guesses ===")
for coll in ["pilpres", "pilpres2024", "results", "hasil", "hitung-suara",
             "dpr", "dpd", "dprd", "lokasi", "tps", "c", "calon",
             "pilpres_2024", "pemilu", "data"]:
    get(f"{BASE}/{coll}")

print("\n=== Document guesses ===")
for doc in ["pilpres/0", "pilpres/11", "pilpres/11/1101", "results/0",
            "hasil/pilpres", "pilpres/11/1101/1101010"]:
    get(f"{BASE}/{doc}")
