import urllib.request,socket
UA={"User-Agent":"Mozilla/5.0"}
for u in ["https://pemilu2024.kpu.go.id/","https://sirekap-obj-data.kpu.go.id/pemilu/hhcw/ppwp.json","https://sirekap-obj-data.kpu.go.id/wilayah/pemilu/ppwp/0.json","https://kawalpemilu.org/h","https://kawalpemilu.org/","https://pemilu2024.datapemilu.id/","https://www.kpu.go.id/","https://web.archive.org/cdx/search/cdx?url=sirekap-obj-data.kpu.go.id/pemilu/hhcw/*&limit=3&output=json"]:
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=20)
        b=r.read(300);print("OK",r.status,u,b[:150])
    except Exception as e: print("FAIL",u,str(e)[:80])
