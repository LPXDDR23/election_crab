import urllib.request,json
H={"User-Agent":"Mozilla/5.0"}
def g(u): return urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=60).read()
for repo in ["terryds/pemilu-2024-scraper","armedi/pemilu-2024"]:
    try:
        r=json.loads(g(f"https://api.github.com/repos/{repo}/releases"))
        print(repo,"releases",len(r))
        for x in r[:5]:
            print(" ",x["tag_name"],[(a["name"],a["size"],a["browser_download_url"]) for a in x["assets"]])
    except Exception as e: print(repo,"ERR",e)
    try:
        c=json.loads(g(f"https://api.github.com/repos/{repo}/contents"))
        print(" files",[x["name"]+("/" if x["type"]=="dir" else "") for x in c])
    except Exception as e: print("ERR",e)
try:
    print(g("https://raw.githubusercontent.com/terryds/pemilu-2024-scraper/master/README.md")[:2500].decode())
except Exception as e: print(e)
