#!/usr/bin/env python3
import re, urllib.request, urllib.error, urllib.parse

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36",
      "Accept": "*/*", "Accept-Language": "id-ID,id;q=0.9,en;q=0.8"}

def get(url, n=900):
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            body = r.read()
            print(f"OK {r.status} {len(body)}B {r.headers.get_content_type()} {url}")
            print(body[:n].decode("utf-8", "replace").replace("\n", " ")[:n])
            return body
    except Exception as e:
        print(f"FAIL {type(e).__name__}: {e} {url}")
        return None

def join(base, p):
    return urllib.parse.urljoin(base, p)

print("=== kawalpemilu.org main JS -> find API base ===")
home = get("https://kawalpemilu.org/", 4000)
scripts = re.findall(r'src="([^"]+\.js[^"]*)"', home.decode() if home else "")
for s in scripts:
    u = join("https://kawalpemilu.org/", s)
    js = get(u, 3000)
    if js:
        txt = js.decode("utf-8", "replace")
        apis = sorted(set(re.findall(r'https?://[^\s"\'<>]+|/api/[^\s"\'<>]+|api/[^\s"\'<>]+', txt)))
        for a in apis[:15]:
            print(f"  [{s}] API? {a[:180]}")

print("\n=== kawal-c1.appspot.com variants ===")
for u in [
    "https://kawal-c1.appspot.com/api/c/0/",
    "https://kawal-c1.appspot.com/api/c/11/",
    "https://kawal-c1.appspot.com/api/c/0?time=1700000000",
]:
    get(u)

print("\n=== infopemilu Dcs_dpr page scripts (find AJAX) ===")
b = get("https://infopemilu.kpu.go.id/Pemilu/2024/Dcs_dpr", 2500)
if b:
    html = b.decode("utf-8", "replace")
    scripts = re.findall(r'src="([^"]+\.js[^"]*)"', html)
    for s in scripts[:10]:
        u = join("https://infopemilu.kpu.go.id/Pemilu/2024/Dcs_dpr", s)
        print("  script:", u)

print("\n=== datapemilu candidate/result JSON guesses ===")
for u in [
    "https://pemilu2024.datapemilu.id/api/peserta-pemilu",
    "https://pemilu2024.datapemilu.id/api/hitung-suara/pilpres",
    "https://pemilu2024.datapemilu.id/api/peserta/dpr-ri",
]:
    get(u, 600)
