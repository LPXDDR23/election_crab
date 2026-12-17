#!/usr/bin/env python3
"""Extract kawalpemilu.org Firebase RTDB paths from its JS bundles."""
import re, os, urllib.request, urllib.parse

UA = {"User-Agent": "Mozilla/5.0", "Accept": "*/*"}
BASE = "https://kawalpemilu.org"
OUT = "/tmp/kawal_js"
os.makedirs(OUT, exist_ok=True)

def get(u):
    req = urllib.request.Request(u, headers=UA)
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read()

home = get(BASE).decode("utf-8", "replace")
srcs = re.findall(r'src="([^"]+\.js[^"]*)"', home)
print("script srcs:", len(srcs))

all_js = ""
for s in srcs:
    u = urllib.parse.urljoin(BASE, s)
    try:
        js = get(u).decode("utf-8", "replace")
        fn = os.path.join(OUT, s.split("/")[-1].split("?")[0])
        open(fn, "w", encoding="utf-8").write(js)
        all_js += "\n" + js
        print(f"OK {len(js):7}B {s}")
    except Exception as e:
        print("FAIL", s, e)

print("\n=== Firebase databaseURL / ref / child path candidates ===")
for pat in [r"databaseURL[^,}]+",
            r"ref\s*\(\s*['\"]([^'\"]+)['\"]",
            r"child\s*\(\s*['\"]([^'\"]+)['\"]",
            r"[\"'](/[A-Za-z0-9_/.-]{1,60})[\"']"]:
    hits = re.findall(pat, all_js)
    # filter to path-like
    paths = [h for h in hits if isinstance(h, str) and ("/" in h or "pilpres" in h or "dpr" in h or "dpd" in h)]
    print(f"--- {pat}: {len(paths)}")
    seen = set()
    for p in paths:
        if p not in seen:
            seen.add(p)
            print("   ", p[:160])

print("\n=== Saved to /tmp/kawal_js ===")
