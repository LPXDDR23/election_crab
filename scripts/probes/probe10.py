#!/usr/bin/env python3
"""Try kawalpemilu public JSON endpoints + Firebase anonymous RTDB read."""
import json, urllib.request, urllib.error

UA = {"User-Agent": "Mozilla/5.0", "Accept": "*/*"}

def get(url, n=700):
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            body = r.read()
            print(f"OK {r.status} {len(body)}B {url}")
            print(body[:n].decode("utf-8", "replace").replace("\n", " ")[:n])
            return body
    except urllib.error.HTTPError as e:
        try: b = e.read()[:500]
        except Exception: b = b""
        print(f"HTTP {e.code} {url} {b!r}")
        return None
    except Exception as e:
        print(f"FAIL {type(e).__name__}: {e} {url}")
        return None

print("=== kawalpemilu.org /api guesses ===")
for p in ["/api/pilpres", "/api/pilpres/11", "/api/pilpres/0",
          "/api/pilpres/result", "/api/result/pilpres",
          "/api/hitung-suara/pilpres", "/api/pilpres/summary",
          "/api/data", "/api"]:
    get("https://kawalpemilu.org" + p)

print("\n=== kawal-c1.appspot.com (no auth) ===")
for p in ["/api/c/0", "/api/c/0/", "/api/c/11", "/api/c/11/",
          "/api/c/0?time=0", "/api/c/"]:
    get("https://kawal-c1.appspot.com" + p)

print("\n=== Firebase RTDB anonymous (expect 401) ===")
for p in ["/pilpres.json", "/pilpres/0.json", "/pilpres/11.json",
          "/pilpres/11/1101.json", "/pilpres/11/1101/1101010.json",
          "/dpr.json", "/dpd.json", "/pilpres/kandidat.json"]:
    get("https://kp24-fd486-default-rtdb.asia-southeast1.firebasedatabase.app" + p)
