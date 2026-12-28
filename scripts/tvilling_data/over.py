import os
import json,re,sys
S=os.environ["TVILLING_WORK"]+"/";O=S+"over/"
src=open("base.py").read();exec(src[src.index("def simp("):src.index("def dissolve(")]);import math
s2=open("kom.py").read();i=s2.index("import math\ndef utm");exec(s2[i:s2.index('print("Oslo')])
J=lambda f:json.load(open(O+f+".json"));I=round
def pk(r):
    o=[I(r[0][0]),I(r[0][1])];x,y=o
    for q in r[1:]:a,b=I(q[0]),I(q[1]);o+=[a-x,b-y];x,y=a,b
    return o
def up(s):
    return re.sub(r"[^\W\d_]+",lambda m:m[0] if len(m[0])<3 and m[0].isupper() and m[0] in("II","IV","I","V","Ø","N","S") else m[0].capitalize(),s or "").strip()
yr=lambda ms:None if ms is None else 1970+int(ms//31556952000)
P=lambda g:(I(g["x"]),I(g["y"]))
hyd=[[a["vannkraftverknavn"],*P(f["geometry"]),a["maksytelse_mw"] or 0,a["idriftsattaar"],a["kommunenavn"],a["vannkraftverknr"]] for f in J("hydro") for a in[f["attributes"]] if f["geometry"] and a["vannkraftverktype"]!="P"]
win=[[a["anleggnavn"],*P(f["geometry"]),a.get("effekt_mw_idrift") or a.get("effekt_mw") or 0,a["forventetproduksjon_gwh"],a.get("antallturbiner"),yr(a.get("forsteidriftdato")),a["kommune"],k] for n,k in(("wind",0),("windnew",1)) for f in J(n) for a in[f["attributes"]]]
KIND={"TN":"tonn","DA":"dekar","STK":"stk.","KG":"kg","M3":"m³","M2":"m²"}
far=[[up(a["navn"]),*P(f["geometry"]),a["kapasitet_lok"],KIND.get(a["kapasitet_unittype"],""),a["til_arter"] or "",a["til_produksjonsform"] or "",0 if a["plassering"]=="LAND" else 1,up(a["kommune"]),a["loknr"],yr(a["klareringsdato"])] for f in J("farm") for a in[f["attributes"]] if f["geometry"]]
R=lambda g,t,least:[pk(r) for r in(ring([tuple(q[:2]) for q in r],t) for r in g["rings"] if len(r)>3) if len(r)>3 and ar(r)>least]
area=[[int(a["id"]),a["name"],a["status"],R(f["geometry"],600,1e6)] for f in J("area") for a in[f["attributes"]]]
def art(a,ks):
    L=[a.get(k) for k in ks];return ", ".join(dict.fromkeys(re.sub(r"^\d+\s*","",x).capitalize() for x in L if x))
def polys(n,ks,t):
    o=[]
    for f in J(n):
        a=f["attributes"]
        if not f.get("geometry"):continue
        r=R(f["geometry"],t,3e4)
        if r:o.append([(a.get("stedsnavn") or "").strip(),art(a,ks),r])
    return o
ks=[f"art_norsk_{i}" for i in range(1,7)];sk=[f"art_norsk{i}" for i in range(1,7)]
fish=polys("active",ks,260)+polys("passive",ks,260);spawn=polys("spawn",sk,260)
grid=[[a["spenning_kv"],[pk(simp([tuple(q[:2]) for q in p],250)) for p in f["geometry"]["paths"] if len(p)>1],k] for n,k in(("trans",0),("sea",1)) for f in J(n) for a in[f["attributes"]]]
NAME={"Kvarts_kvartsitt_til_silisiummetall":"Kvarts til silisium","REE":"Sjeldne jordarter","Jern-Titan":"Jern og titan","PGM":"Platinametaller","Soelv":"Sølv"}
m={}
for k,L in J("min").items():
    for lo,la in L:m.setdefault((lo,la),[]).append(NAME.get(k,k))
mi=[[", ".join(v),*map(I,utm(*k))] for k,v in m.items()]
b=json.load(open(O+"berg/Geologi_0000_Norge_25833_Bergrettigheter_GeoJSON.geojson"))["bergrettigheter.bergrettighet"]["features"]
# the holder is left out: some may be private persons
right=[[p["mineraltype"] or "",p["objtype"],(p["utstedtdato"] or "")[:4],[pk(r) for r in(ring([tuple(q[:2]) for q in r],60) for r in g["coordinates"]) if len(r)>3]] for f in b for p,g in[(f["properties"],f["geometry"])] if g["type"]=="Polygon"]
out={"hydro":hyd,"wind":win,"farm":far,"area":area,"fish":fish,"spawn":spawn,"grid":grid,"min":mi,"right":right}
for k,v in out.items():
    t=json.dumps(v,ensure_ascii=False,separators=(",",":"));open(f"lag-{k}.json","w").write(t);print(k,len(v),len(t)//1024,"kB",str(v[0])[:110])
print("MW",sum(h[3] for h in hyd),sum(w[3] for w in win if not w[8]),"laks tonn",sum(f[3] or 0 for f in far if f[4]=="tonn" and"Laks" in f[5]),{a[0]:a[2] for a in area},set(r[1] for r in right))
