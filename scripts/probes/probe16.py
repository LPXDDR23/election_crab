import urllib.request
UA={"User-Agent":"Mozilla/5.0","Origin":"https://kawalpemilu.org","Referer":"https://kawalpemilu.org/"}
for u in ["https://kp24-fd486.et.r.appspot.com/h?id=","https://kp24-fd486.et.r.appspot.com/h?id=0","https://kp24-fd486.et.r.appspot.com/c?id=0","https://kp24-fd486.et.r.appspot.com/","https://kawal-c1.appspot.com/api/c/0","https://us-central1-kp24-fd486.cloudfunctions.net/"]:
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=25)
        print("OK",r.status,u,r.read(500))
    except Exception as e: print("FAIL",u,str(e)[:100], getattr(e,'read',lambda:b'')()[:200])
