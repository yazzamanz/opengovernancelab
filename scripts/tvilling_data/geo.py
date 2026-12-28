import os
import json,glob,collections,urllib.request as u,math
S=os.environ["TVILLING_WORK"]
corr={x["targetCode"]:(x["sourceCode"],x["sourceName"]) for x in json.load(u.urlopen("https://data.ssb.no/api/klass/v1/classifications/103/correspondsAt.json?targetClassificationId=1&date=2026-01-01"))["correspondenceItems"]}
def simp(P,tol):
    if len(P)<3:return P
    keep={0,len(P)-1};st=[(0,len(P)-1)]
    while st:
        a,b=st.pop();ax,ay=P[a];bx,by=P[b];dx,dy=bx-ax,by-ay;L=math.hypot(dx,dy);m=0;k=None
        for i in range(a+1,b):
            d=abs((P[i][0]-ax)*dy-(P[i][1]-ay)*dx)/L if L else math.hypot(P[i][0]-ax,P[i][1]-ay)
            if d>m:m,k=d,i
        if m>tol:keep.add(k);st+=[(a,k),(k,b)]
    return[P[i] for i in sorted(keep)]
out={};miss=collections.Counter()
for f in sorted(glob.glob(S+"/geo/x_*_4258_*/*_Grunnkrets_GeoJSON.geojson")):
    d=json.load(open(f,encoding="utf-8-sig"))
    d=d if "features" in d else next(v for v in d.values() if isinstance(v,dict) and "features" in v)
    E=collections.defaultdict(collections.Counter);nm={}
    pr=d["features"][0]["properties"]
    key=next(k for k in pr if k.lower()=="grunnkretsnummer")
    for q in d["features"]:
        c=corr.get(str(q["properties"][key]))
        if not c: miss[f.split("_")[-5] if 0 else f[-60:-40]]+=1;continue
        nm[c[0]]=c[1];g=q["geometry"];polys=[g["coordinates"]] if g["type"]=="Polygon" else g["coordinates"]
        for p in polys:
            for r in p:
                R=[(round(x[0],7),round(x[1],7)) for x in r]
                for a,b in zip(R,R[1:]):
                    if a!=b:E[c[0]][(a,b) if a<b else(b,a)]+=1
    for code,C in E.items():
        nb=collections.defaultdict(list)
        for(a,b),n in C.items():
            if n%2:nb[a].append(b);nb[b].append(a)
        used=set();rings=[]
        for s in list(nb):
            for t in nb[s]:
                e=(s,t) if s<t else(t,s)
                if e in used:continue
                ring=[s];cur=s;nxt=t
                while True:
                    used.add((cur,nxt) if cur<nxt else(nxt,cur));ring.append(nxt);cur=nxt
                    if cur==s:break
                    o=[z for z in nb[cur] if((cur,z) if cur<z else(z,cur)) not in used]
                    if not o:break
                    nxt=o[0]
                if ring[0]==ring[-1] and len(ring)>8:
                    m=len(ring)//2;k=math.cos(math.radians(ring[0][1]));Q=[(x*k,y) for x,y in ring];ks=simp(Q[:m+1],.00035)[:-1]+simp(Q[m:],.00035);area=abs(sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(ks,ks[1:])))/2
                    if area>2e-6:rings.append([v for x,y in ks for v in(round(x/k*1e4),round(y*1e4))])
        out[code]=[nm[code],rings]
print(len(out),collections.Counter(k[:4] for k in out),miss,sum(len(r)//2 for v in out.values() for r in v[1]),len(json.dumps(out)))
def q(t,sel):
    r=json.load(u.urlopen(u.Request(f"https://data.ssb.no/api/v0/no/table/{t}",json.dumps({"query":[{"code":c,"selection":{"filter":"item","values":v}} for c,v in sel.items()],"response":{"format":"json-stat2"}}).encode(),{"Content-Type":"application/json"})))
    import itertools;ks=[sorted(r["dimension"][d]["category"]["index"],key=r["dimension"][d]["category"]["index"].get) for d in r["id"]];return[(dict(zip(r["id"],k)),v) for k,v in zip(itertools.product(*ks),r["value"])]
m=json.load(u.urlopen("https://data.ssb.no/api/v0/no/table/10826"))["variables"];reg={v:t for v,t in zip(m[0]["values"],m[0]["valueTexts"])}
print([ (k,v) for k,v in reg.items() if not k.startswith("0301")][:6],len(reg))
ages=m[2]["values"];ys=[str(y) for y in range(2016,2027)];B={}
want=[r for r in reg if r[:6] in out and(len(r)==7 and r.startswith("0301") or len(r)==6 and not r.startswith("0301"))]
for i in range(0,len(want),20):
    for c,v in q("10826",{"Region":want[i:i+20],"Kjonn":["1","2"],"Alder":ages,"ContentsCode":["Personer"],"Tid":ys}):
        a=int(c["Alder"][:3]);b=B.setdefault(c["Region"],{}).setdefault(c["Tid"],[0,0,0,0]);v=v or 0;b[0]+=v
        if a<=5:b[1]+=v
        if 6<=a<=15:b[2]+=v
        if a>=80:b[3]+=v
print(len(B),{r:(reg[r],B[r]["2026"]) for r in list(B)[:50:6]},len(set(r[:6] for r in B)))
json.dump({"shapes":out,"pop":{},"raw":B,"names":{r:reg[r] for r in B}},open(S+"/ws/bydel.json","w"),ensure_ascii=False)
