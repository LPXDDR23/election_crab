import urllib.request,json,os
H={"User-Agent":"Mozilla/5.0","Origin":"https://kawalpemilu.org","Referer":"https://kawalpemilu.org/"}
def g(u):
    return urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=60).read()
os.makedirs("data/raw/kawalpemilu",exist_ok=True)
t=g("https://kawalpemilu.org/assets/tps2.json");open("data/raw/kawalpemilu/tps2.json","wb").write(t)
j=json.loads(t);print(list(j.keys()))
for k,v in j.items():
    print(k,type(v),(len(v) if hasattr(v,'__len__') else v), (list(v.items())[:3] if isinstance(v,dict) else str(v)[:200]))
d=g("https://firestore.googleapis.com/v1/projects/kp24-fd486/databases/(default)/documents/h/i3171061003")
open("data/raw/kawalpemilu/sample_i3171061003.json","wb").write(d);print(len(d))
