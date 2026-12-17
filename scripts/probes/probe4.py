#!/usr/bin/env python3
import re, urllib.request
UA = {"User-Agent": "Mozilla/5.0", "Accept": "*/*"}

def get(u, n=200000):
    req = urllib.request.Request(u, headers=UA)
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.read().decode("utf-8", "replace")

h = get("https://infopemilu.kpu.go.id/Pemilu/2024/Dcs_dpr")
print("len", len(h))
for m in re.finditer(r".{0,120}(?:ajax|DataTable|\.json|Dcs_dpr|Peserta|calon|dapil|url\s*:).{0,180}", h, re.I | re.S):
    print(m.group(0).replace("\n", " ")[:340])
    print("----")
