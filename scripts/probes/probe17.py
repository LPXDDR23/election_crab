import urllib.request
H={"User-Agent":"Mozilla/5.0","Origin":"https://kawalpemilu.org","Referer":"https://kawalpemilu.org/"}
B="https://firestore.googleapis.com/v1/projects/kp24-fd486/databases/(default)/documents/h/"
for d in ["i","i31","i3171","i3171061003"]:
    u=B+d
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=25)
        print("OK",d,r.read(700))
    except Exception as e: print("FAIL",d,e, getattr(e,'read',lambda:b'')()[:200])
