import json,glob
S=os.environ["TVILLING_WORK"];D=S+"/exoh/data/"
FY={"03":"Oslo","11":"Rogaland","15":"Møre og Romsdal","18":"Nordland","31":"Østfold","32":"Akershus","33":"Buskerud","34":"Innlandet","39":"Vestfold","40":"Telemark","42":"Agder","46":"Vestland","50":"Trøndelag","55":"Troms","56":"Finnmark"}
b=json.load(open(S+"/nbwls/kartverket/kommunegrenser.json"));by=json.load(open("bydel.json"))
P={}
for l in open(S+"/nbwoh/ssb/ssb_population_by_age.jsonl"):
    r=json.loads(l)
    if r.get("series")=="registered": P.setdefault(r["region_code"],{})["2026"]=r["years"]["2026"]; sample=r
    elif r.get("alternative")=="MMMM":
        for y,v in r["years"].items():
            if y!="2026": P.setdefault(r["region_code"],{})[y]=v
print({k:(v if not isinstance(v,(list,dict)) else type(v).__name__) for k,v in sample.items()},len(P),sorted(P["1103"])[:3],sorted(P["1103"])[-1])
codes=sample["age_codes"];old=[i for i,a in enumerate(codes) if int(a[:3])>=80]
kj={k["region_code"]:k for k in json.load(open(D+"kommuner.json"))["kommuner"]}
M={}
def put(m,code,y,v):
    if v is not None: M.setdefault(m,{}).setdefault(code,{})[str(y)[-4:]]=v
rows=[]
for f in sorted(glob.glob(D+"kommune/*.json")):
    k=json.load(open(f));c=k["region_code"];pop=P[c];tot={y:sum(v) for y,v in pop.items()}
    rows.append([c,k["region_name"].split(" - ")[0],FY[c[:2]],tot["2026"],1 if k["robek"] and k["robek"].get("listed") else 0])
    for y,v in pop.items(): put("old",c,y,round(sum(v[i] for i in old)/tot[y]*100,1));put("people",c,y,round((tot[y]/tot["2026"]-1)*100,1))
    for x in k["key_figures"]:
        if x["figure"] in("free_reserve","net_operating_result","net_loan_debt"): put(x["figure"],c,x["year"],x["value"])
    for o in k["outlook"]:
        if o["id"] in("fh-low-income-children","fh-living-alone-75","fh-neet","fh-loneliness","climate-sea-level","climate-precipitation"):
            for q in o["figures"]: put(o["id"],c,q["period"],q["value"])
        if o["id"]=="dsb-ku-ros-year":
            for q in o["figures"]:
                if q["text"] and q["text"].isdigit(): put("ros",c,q["period"],int(q["text"]))
    g=k["state_grants"]
    if g and g.get("change") is not None: put("grant",c,2027,round(g["change"]*1000/tot["2026"]))
    s=kj[c]["spending"]
    care=[s.get(i) for i in("cost:omsorg-hjemme","cost:omsorg-institusjon","cost:omsorg-aktivisering")]
    if all(care): put("care",c,2025,round(sum(x[0] for x in care)*1000/tot["2026"]))
for r,v in by["raw"].items():
    c=r[:6]
    for y,(n,small,school,o) in v.items():
        if n: put("b-old",c,y,round(o/n*100,1));put("b-small",c,y,round(small/n*100,1));put("b-school",c,y,round(school/n*100,1))
        if n and v["2016"][0]: put("b-people",c,y,round((n/v["2016"][0]-1)*100,1))
brow=[[c,n,{"0301":"Oslo","1103":"Stavanger","4601":"Bergen","5001":"Trondheim"}[c[:4]],next((v["2026"][0] for r,v in by["raw"].items() if r[:6]==c),0),0] for c,(n,_) in by["shapes"].items()]
print({m:(len(v),sorted({y for x in v.values() for y in x})[:2],sorted({y for x in v.values() for y in x})[-1]) for m,v in M.items()});print(len(rows),sum(r[4] for r in rows),brow[:3],[x for x in brow if not x[3]])
d=json.load(open("data.json"));d["kom"]={"rows":rows,"bydel":brow,"m":M};json.dump(d,open("data.json","w"),ensure_ascii=False,separators=(",",":"))

import math
def utm(lon,lat,z0=15):   # to EUREF89 / UTM 33, the grid the hazard map is in (Krüger's series)
    A=6378137.;f=1/298.257222101;n=f/(2-f);Aa=A/(1+n)*(1+n*n/4+n**4/64);al=[n/2-2*n*n/3+5*n**3/16,13*n*n/48-3*n**3/5,61*n**3/240];e=2*math.sqrt(n)/(1+n)
    p=math.radians(lat);l=math.radians(lon-z0);t=math.sinh(math.atanh(math.sin(p))-e*math.atanh(e*math.sin(p)));xi=math.atan2(t,math.cos(l));eta=math.atanh(math.sin(l)/math.sqrt(1+t*t))
    return 500000+.9996*Aa*(eta+sum(a*math.cos(2*j*xi)*math.sinh(2*j*eta) for j,a in enumerate(al,1))),.9996*Aa*(xi+sum(a*math.sin(2*j*xi)*math.cosh(2*j*eta) for j,a in enumerate(al,1)))
print("Oslo rådhus",utm(10.7336,59.9119))
def pack(r):
    P=[tuple(round(v) for v in utm(r[i]/1e4,r[i+1]/1e4)) for i in range(0,len(r),2)];o=list(P[0])
    for a,b in zip(P,P[1:]): o+=[b[0]-a[0],b[1]-a[1]]
    return o
H=json.load(open(S+"/hz/farekart.json"));kinds={"school":"Skole","nursing_home":"Sykehjem","hospital":"Sykehus","fire_station":"Brannstasjon","police":"Politistasjon","town_hall":"Rådhus","airport":"Flyplass"}
files=[c for c in "0301 1103 4601 5001 3301 4216 5501 3411 1506 5601".split()]
import shutil,os
for c in files:
    h=json.load(open(S+"/hz/"+c+".json"));json.dump({q:h[q] for q in("origin","size","base","zones","read_on")}|{"places":[[p["name"],kinds.get(p["kind"],p["kind"]),p["at"][0],{a:b["state"] for a,b in p["hazards"].items()}] for p in h["places"]]},open("fare-"+c+".json","w"),ensure_ascii=False,separators=(",",":"))
json.dump({"k":{c:[pack(r) for r in v] for c,v in b["kommuner"].items()},"b":{c:[pack(r) for r in s] for c,(n,s) in by["shapes"].items()},"land":H["outline"],"in":[[*p[:2],kinds.get(p[2],p[2]),*p[3:]] for p in H["in_zone"]],"lines":H["exposed"],"read":H["read_on"],"files":files},open("map.json","w"),ensure_ascii=False,separators=(",",":"))
print(os.path.getsize("data.json"),os.path.getsize("map.json"),sum(os.path.getsize("fare-"+c+".json") for c in files))
