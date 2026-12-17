#!/usr/bin/env python3
import re, urllib.request, json
UA = {"User-Agent": "Mozilla/5.0", "Accept": "*/*"}

def get(u):
    req = urllib.request.Request(u, headers=UA)
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.read().decode("utf-8", "replace")

def ajax_endpoints(html):
    return sorted(set(re.findall(r"url:\s*'([^']+)'", html)))

for page in ["Dcs_dpd", "Dcs_dprd", "Dcs_dprprov"]:
    url = f"https://infopemilu.kpu.go.id/Pemilu/{page}"
    print(f"\n===== {page} =====")
    h = get(url)
    print("ajax urls:", ajax_endpoints(h)[:12])
    # also the data-table load url pattern
    for m in re.finditer(r"\.ajax\.url\('([^']+)'", h):
        print("  table ajax:", m.group(1)[:160])

print("\n===== Presidential peserta AJAX =====")
h = get("https://infopemilu.kpu.go.id/Pemilu/Peserta_pemilu")
for m in re.finditer(r"url:\s*'([^']+)'", h):
    print("  ajax:", m.group(1)[:160])
for m in re.finditer(r"https?://[^\"'<>]+(?:api|json|ajax)[^\"'<>]*", h):
    print("  api?:", m.group(0)[:160])
