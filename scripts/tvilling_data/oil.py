import json,csv,collections,os
S=os.environ["TVILLING_WORK"]+"/";exec(open("base.py").read().split("B={}")[0]);S+="/"
R=lambda f:list(csv.DictReader(open(S+"sodir/"+f+".csv",encoding="utf-8-sig")));n=lambda x:float(x or 0)
pr=collections.defaultdict(dict);rs=collections.defaultdict(dict)
for r in R("field_production_yearly"): pr[int(r["prfNpdidInformationCarrier"])][r["prfYear"]]=[round(n(r[k]),3) for k in("prfPrdOilNetMillSm3","prfPrdGasNetBillSm3","prfPrdNGLNetMillSm3","prfPrdCondensateNetMillSm3","prfPrdOeNetMillSm3")]
for r in R("field_reserves"): rs[int(r["fldNpdidField"])][r["fldVersion"]]=[round(n(r[k]),2) for k in("fldRecoverableOE","fldRemainingOE","fldRemainingOil","fldRemainingGas")]
A={"North sea":"Nordsjøen","Norwegian sea":"Norskehavet","Barents sea":"Barentshavet"};T={"OIL":"Olje","GAS":"Gass","OIL/GAS":"Olje og gass","GAS/CONDENSATE":"Gass og kondensat","OIL/CONDENSATE":"Olje og kondensat"};ST={"Producing":"I produksjon","Shut down":"Stengt","Approved for production":"Vedtatt utbygd"}
def nm(s): return " ".join(w if any(c.isdigit() for c in w) else w.capitalize() for w in s.split())
F=[]
for f in json.load(open(S+"sodir/l7100.json"))["features"]:
    p=f["properties"];g=f["geometry"] or {"type":"MultiPolygon","coordinates":[]};P=[g["coordinates"]] if g["type"]=="Polygon" else g["coordinates"];rr=[ring([tuple(x[:2]) for x in r],120) for q in P for r in q if len(r)>3];rr=[r for r in rr if len(r)>3]
    i=p["fldNpdidField"];F.append([i,nm(p["fldName"]),T.get(p["fldHcType"],p["fldHcType"]),ST[p["fldCurrentActivitySatus"]],A[p["fldMainArea"]],p["cmpLongName"],p["fldDiscoveryYear"],p["fldMainSupplyBase"],p["fldFactPageUrl"],[pack(r) for r in rr],pr.get(i,{}),rs.get(i,{})])
ids={f[0] for f in F};lost={i for i in pr if i not in ids};print(len(F),"production of others",len(lost),round(sum(v[4] for i in lost for v in pr[i].values()),1))
pipe=[]
for f in json.load(open(S+"sodir/l6100.json"))["features"]:
    p=f["properties"];g=f["geometry"]
    if not g:continue
    L=[g["coordinates"]] if g["type"]=="LineString" else g["coordinates"]
    if p["pplCurrentPhase"]=="DECOMMISSIONED":continue
    pipe.append([p["pplMapLabel"] or p["pplBelongsToName"],{"Gas":"gas","Oil":"oil","Condensate":"oil","Co2 injection":"co2"}.get(p["pplMedium"],"gas"),[pack(simp([tuple(x[:2]) for x in l],250)) for l in L if len(l)>1]])
fac=[]
for f in json.load(open(S+"sodir/l6000.json"))["features"]:
    p=f["properties"]
    if p["fclPhase"]!="IN SERVICE" or p["fclNationCode2"]!="NO":continue
    if not (f["geometry"] or {}).get("coordinates"):continue
    k=p["fclKind"] or ""
    if k=="ONSHORE FACILITY" or p["fclSurface"]=="Y" and p["fclFixedOrMoveable"]=="FIXED": fac.append([nm(p["fclName"]),*map(int,f["geometry"]["coordinates"][:2]),1 if k=="ONSHORE FACILITY" else 0])
print(len(pipe),len(fac),sum(x[3] for x in fac),[x[0] for x in fac if x[3]][:20])
tot={r["prfYear"]:[n(r[k]) for k in("prfPrdOilNetMillSm3","prfPrdGasNetBillSm3","prfPrdNGLNetMillSm3","prfPrdCondensateNetMillSm3","prfPrdOeNetMillSm3")] for r in R("field_production_totalt_NCS_year__DisplayAllRows")}
b=json.load(open(S+"exne/data/state_budget.json"))["balance"]
json.dump({"f":F,"pipe":pipe,"fac":fac,"tot":tot,"money":{str(x["year"]):round(x["petroleum_income"]/1e9,1) for x in b}},open("oil.json","w"),ensure_ascii=False,separators=(",",":"));print(os.path.getsize("oil.json"),{str(x["year"]):x["petroleum_income"] for x in b},[(f[1],f[11].get("2025")) for f in F if f[1]=="Troll"])
