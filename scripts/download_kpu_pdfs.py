import os,urllib.request,time
B="https://jdih.kpu.go.id/data/data_kepkpu/2024kpt360"
prov="Aceh Sumut Sumbar Riau Jambi Sumsel Bengkulu Lampung Babel Kepri DKIJakarta Jabar Jateng DIY Jatim Banten Bali NTB NTT Kalbar Kalteng Kalsel Kaltim Kaltara Sulut Sulteng Sulsel Sultra Gorontalo Sulbar Maluku Malut Papua Pabar Papsel Pateng PapuaPegunungan PBD".split()
urls=[B+".pdf","https://jdih.kpu.go.id/data/data_abstrakkepkpu/2024abskpt360.pdf"]+[f"{B}_L{i}.pdf" for i in (1,2,3,4)]
for n,p in enumerate(prov,1):
    urls.append(f"{B}_L5.{n}{p}.pdf")
    if n!=11: urls.append(f"{B}_L6.{'.' if n==18 else ''}{n}{p}.pdf")
d=r"d:\Codes\BOTSandbox\data\raw\kpu_pdf";os.makedirs(d,exist_ok=True)
ok=0
for u in urls:
    f=os.path.join(d,u.rsplit("/",1)[1])
    if os.path.exists(f): ok+=1;continue
    try:
        b=urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"}),timeout=120).read()
        if b[:4]==b"%PDF": open(f,"wb").write(b);ok+=1;print("ok",len(b),u.rsplit("/",1)[1])
        else: print("notpdf",u)
    except Exception as e: print("FAIL",u,e)
print(ok,"/",len(urls))
