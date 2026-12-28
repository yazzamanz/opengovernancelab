from q import get
import json
x=get("https://kart.nve.no/enterprise/rest/services/Nettomraader/MapServer/0/query",where="1=1",outFields="*",outSR=25833,maxAllowableOffset=800,f="json")
json.dump(x["features"],open("zones.json","w"),ensure_ascii=False);print([(f["attributes"],len(f["geometry"]["rings"])) for f in x["features"]])
def tab(t):
    d=json.load(open("ssb"+t+".json"));import itertools
    ids=d["id"];K=[list(d["dimension"][i]["category"]["index"]) for i in ids];L=[d["dimension"][i]["category"]["label"] for i in ids]
    return {k:v for k,v in zip(itertools.product(*[[l[c] for c in ks] for ks,l in zip(K,L)]),d["value"])},ids
a,i=tab("14093");print(i,list(a)[:2]);b,_=tab("14092")
T=sorted({k[-1] for k in a})[-12:];print(T)
for z in("Norge","Sørøst-Norge","Sørvest-Norge","Midt-Norge","Nord-Norge","Vest-Norge"):
    p=sum(v for k,v in a.items() if k[0]==z and k[1]=="Produksjon i alt" and k[-1] in T)/1e6;c=sum(v or 0 for k,v in b.items() if k[0]=="I alt" and k[1]==z and k[-1] in T)/1e6;print(z,round(p,1),round(c,1),round(p-c,1))
