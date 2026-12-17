#!/usr/bin/env python3
"""Firebase anonymous auth + RTDB read for kawalpemilu."""
import json, urllib.request, urllib.error

API_KEY = "AIzaSyBbLVuESLAgRiadGXI-Y7nn7SpHivD7sOo"
RTDB = "https://kp24-fd486-default-rtdb.asia-southeast1.firebasedatabase.app"

UA = {"User-Agent": "Mozilla/5.0", "Content-Type": "application/json"}

def post(url, body, n=800):
    data = json.dumps(body).encode() if body else b""
    req = urllib.request.Request(url, data=data, headers=UA, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        return e.read()[:500]

def get(url, n=700):
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        return e.read()[:500]
    except Exception as e:
        return f"FAIL {e}".encode()

# 1. anonymous sign-in
print("=== signInAnonymously ===")
resp = post(f"https://identitytoolkit.googleapis.com/v1/accounts:signInAnonymously?key={API_KEY}", {})
print(resp[:700])
try:
    tok = json.loads(resp)["idToken"]
    print("GOT idToken:", tok[:40], "...")
except Exception:
    print("no token")
    tok = None

# 2. read RTDB root + paths with auth
if tok:
    for p in [".json", "/pilpres.json", "/pilpres/0.json", "/pilpres/11.json",
              "/pilpres/11/1101.json", "/dpr.json", "/dpd.json",
              "/pilpres/kandidat.json", "/pilpres/hitung.json"]:
        url = RTDB + p + "?auth=" + tok
        b = get(url, 600)
        print(f"\n{p} -> {b[:600]!r}")
