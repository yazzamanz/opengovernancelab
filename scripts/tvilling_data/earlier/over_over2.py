import json,itertools,collections as C,re,sys
sys.argv=["x"];src=open("../ws/over.py").read();exec(src[:src.index("hyd=[[")].replace('open("base.py")','open("../ws/base.py")').replace('open("kom.py")','open("../ws/kom.py")'))
R=lambda g,t,least:[pk(r) for r in(ring([tuple(q[:2]) for q in r],t) for r in g['rings'] if len(r)>3) if len(r)>3 and ar(r)>least]
def tab(t):
    d=json.load(open("ssb"+t+".json"));ids=d["id"];K=[sorted(d["dimension"][i]["category"]["index"],key=d["dimension"][i]["category"]["index"].get) if isinstance(d["dimension"][i]["category"]["index"],dict) else d["dimension"][i]["category"]["index"] for i in ids];L=[d["dimension"][i]["category"]["label"] for i in ids]
    return dict(zip(itertools.product(*[[l[c] for c in ks] for ks,l in zip(K,L)]),d["value"]))
w=lambda n,v:(open("../ws/lag-"+n+".json","w").write(json.dumps(v,ensure_ascii=False,separators=(",",":"))),print(n,len(v),str(v)[:160]))
# spawning, every species, with the months
MO={m:i for i,m in enumerate("JAN FEB MAR APR MAI JUN JUL AUG SEP OKT NOV DES".split())};sp=[];odd=C.Counter()
for f in json.load(open("spawnall.json")):
    a=f["attributes"]
    if not f.get("geometry"):continue
    A=[]
    for i in range(1,9):
        n=a.get(f"art_norsk{i}") or a.get(f"art_norsk_{i}")
        if not n:continue
        s=a.get(f"tidsstart{i}");e=a.get(f"tidsslutt{i}") or a.get(f"tidsstopp{i}");odd[(s in MO,e in MO)]+=1
        A.append([re.sub(r"^\d+\s*","",n).capitalize(),MO.get(s,-1),MO.get(e,-1)])
    r=R(f["geometry"],260,3e4)
    if r:sp.append([(a["stedsnavn"] or "").strip(),A,r])
print(odd);w("spawn",sp)
G={"MetallerWMS2":0,"IndustrimineralerWMS3":1,"NatursteinWMS3":2};B={"internasjonalBetydning":4,"nasjonalBetydning":3,"regionalBetydning":2,"lokalBetydning":1,"litenLokalBetydning":1,"ikkeVurdert":0}
dep=[]
for x in json.load(open("sheets.json")):
    if not x or not x[5]:continue
    X,Y=map(I,utm(float(x[5]),float(x[6])));t=x[13];n=lambda p:(re.search(p+r" (\d+) kilotonn",t) or [0,None])[1]
    k=(re.search(r"Aktivitet (Prospektering|Gruvedrift|Steinbrudd|Prøvedrift|Røsking)",t) or [0,""])[1]
    dep.append([x[1],X,Y,G[x[0]],B[x[8]],x[10] or x[9],x[7] or "",k,n("Gjenværende ressurs") and int(n("Gjenværende ressurs")),n("Historisk produksjon") and int(n("Historisk produksjon")),int(x[12])])
w("dep",dep);print(sum(d[8] is not None for d in dep))
p,c=tab("14093"),tab("14092");T=sorted({k[-1] for k in p})[-12:];kk=list(c)[0];print(kk,T[0],T[-1])
Z={"NO 1":"Sørøst-Norge","NO 2":"Sørvest-Norge","NO 3":"Midt-Norge","NO 4":"Nord-Norge","NO 5":"Vest-Norge"};zo=[]
for f in json.load(open("zones.json")):
    n=Z[f["attributes"]["budomr"]];s=lambda t,g:(lambda V:None if len(V)<12 or None in V else round(sum(V)/1e6,1))([v for k,v in t.items() if n in k and g in k and k[-1] in T])
    zo.append([n,s(p,"Produksjon i alt"),s(c,"I alt"),[[g,s(c,g)] for g in("Husholdninger","Tertiærnæringer","Kraftintensiv industri","Bergverksdrift og utvinning av råolje og naturgass")],R(f["geometry"],900,1e8)])
w("zone",zo);print([z[:4] for z in zo])
ref=json.load(open("../ws/lag-ref.json"));u=tab("14489");Y=sorted({k[-1] for k in u})
S14=["SSB, tabell 14489","https://www.ssb.no/statbank/table/14489"]
for key,name,g in(("pet","Strøm til olje- og gassutvinning","Utvinning av råolje og naturgass samt tjenester tilknyttet denne virksomheten"),("ind","Strøm til kraftintensiv industri","Kraftintensiv industri"),("hus","Strøm til husholdninger","Husholdninger")):
    v=[next((q for k,q in u.items() if g in k and k[-1]==y),None) for y in Y];ref[key]={"name":name,"unit":"TWh","y":int(Y[0]),"v":[None if q is None else round(q/1000,1) for q in v],"last":int(Y[-1]),"src":S14};print(key,ref[key]["v"][-4:])
json.dump(ref,open("../ws/lag-ref.json","w"),ensure_ascii=False,separators=(",",":"))
m=tab("14091");Tm=sorted({k[-1] for k in m});print(Tm[0],Tm[-1])
