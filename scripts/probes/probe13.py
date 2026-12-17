#!/usr/bin/env python3
import re
js = open("/tmp/kawal_js/main-JHOUUSF7.js", encoding="utf-8").read()
for token in ["get(", "onValue", "on(", "child(", "ref(", "query(", "orderBy",
              "limitToFirst", "equalTo", "startAt", "endAt", ".json", "auth",
              "signIn", "token", "idToken", "getToken"]:
    idxs = [m.start() for m in re.finditer(re.escape(token), js)]
    print(f"{token}: {len(idxs)}")

# Show contexts of 'get(' that look like firebase reads
print("\n=== contexts of get( ===")
for m in list(re.finditer(r"get\(", js))[:20]:
    s = max(0, m.start()-100); e = min(len(js), m.end()+150)
    print(js[s:e].replace("\n", " "))
    print("----")
