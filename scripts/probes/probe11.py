#!/usr/bin/env python3
import re
js = open("/tmp/kawal_js/main-JHOUUSF7.js", encoding="utf-8").read()
print("len js:", len(js))
print("pilpres count:", js.count("pilpres"))
print("dpr count:", js.count("dpr"))
print("dpd count:", js.count("dpd"))
print("kp24 count:", js.count("kp24-fd486"))
print("\n--- contexts around pilpres ---")
for m in re.finditer(r"pilpres", js):
    s = max(0, m.start()-120); e = min(len(js), m.end()+120)
    print(js[s:e].replace("\n", " "))
    print("----")
    if m.start() > 50000:
        break
