import os
import json,datetime as D,sys,re
S=os.environ["TVILLING_WORK"];X=S+"/exne/data/"
L=lambda f:json.load(open(X+f+".json"))
D0=D.date(2014,1,1);day=lambda s:(D.date.fromisoformat(s[:10])-D0).days
p=L("pyramid");N=p["nodes"];ix={n["id"]:i for i,n in enumerate(N)}
K={"law":0,"forskrift":1,"guidance":2,"service":3,"form":4}
docs=[[n["name"],K[n["t"]],(n["m"] or [-1])[0],day(n["changed"]) if n.get("changed") else None,n["id"].split(":",1)[1] if n["t"] in("law","forskrift") else n["id"]] for n in N]
for i,n in enumerate(N):
    if n.get("url"): docs[i].append(n["url"])
t=L("twin_time");C=[[day(c[0]),ix.get(t["documents"][c[1]],-1),"" if c[2] is None else t["acts"][c[2]],c[3],c[4]] for c in t["changes"]]
miss=sum(c[1]<0 for c in C);C=[c for c in C if c[1]>=0]
co=L("coming_changes")["rows"];F=[]
for r in co:
    if r["document_id"] in ix: F.append([day(r["date"]) if r["date"] else None,ix[r["document_id"]],r["act_id"] or "",sorted({q["change"] for q in r["parts"]}),r["date"]])
print("changes",len(C),"no doc",miss,"coming",len(F),F[0])
b=L("state_budget");tb=t["budgets"]
money={"years":tb["years"],"in":[[i["id"],i["title"],i["what"]] for i in b["income"]],"out":[[i["id"],i["title"],i["what"]] for i in b["receivers"]],"ain":{i["id"]:[round(a/1e8)/10 for a in i["amounts"]] for i in tb["income"]},"aout":{i["id"]:[round(a/1e8)/10 for a in i["amounts"]] for i in tb["receivers"]}}
fund={q["year"]:q["from_fund"] for q in b["balance"]}
print({i:len(v) for i,v in money["ain"].items()},set(x[0] for x in money["in"])-set(money["ain"]),set(x[0] for x in money["out"])-set(money["aout"]), {k:v for k,v in tb.items() if k in("fund","left_over")})
print("sum in/out 2026", sum(v[12] for v in money["ain"].values()),sum(v[12] for v in money["aout"].values()))
sv=[]
for s in L("service_types"):
    base=[ix[l["document_id"]] for l in s["legal_basis"] if l["document_id"] in ix]; base=list(dict.fromkeys(base))
    sv.append([s["label"],s["field"] or "Uten område",s["level"],base,s["id"].split(":")[1],s["result"] or "",s["recipients"] or ""])
print("services",len(sv),len({s[1] for s in sv}),{s[2] for s in sv})
st=L("law_stack");d1=D.date(2001,1,1);ys=[(D.date(y,12,31) if y<2026 else D.date(2026,12,28)) for y in range(2013,2027)];stack=[]
for l in st["laws"]:
    lid,title,fr,to,sec=l[:5];a=[]
    for y in ys:
        k=(y-d1).days
        if fr>k or (to is not None and to<=k): a.append(None);continue
        if not sec: a.append(-1);continue
        tot=n=0
        for s in sec:
            gone=s[1];q=s[2:];cur=0
            if gone is not None and gone<=k: continue
            for dd,ch in zip(q[::2],q[1::2]):
                if dd<=k: cur=ch
            if cur: tot+=cur;n+=1
        a.append([tot,n])
    if any(x is not None for x in a): stack.append([ix.get(lid,-1),title,[x if x is None or x==-1 else x[0] for x in a],[0 if x in(None,-1) else x[1] for x in a]])
print("stack",len(stack),st["section_columns"],[sum(s[2][k] is not None for s in stack) for k in(0,13)],[sum(s[3][k] for s in stack) for k in(0,13)],[sum(s[2][k]==-1 for s in stack) for k in(0,13)])
sys.path[:0]=[];from ogl_publish import overhead as O
r=[json.loads(l) for l in open(S+"/adm/state.jsonl") if '"public_work"' in l];dr={d["code"]:d for d in map(json.loads,open("/home/user/opengovernancelab/core/publish/drafts/model_drafts.jsonl")) if d["kind"]==O.KIND}
occ={};spend={}
for y in("2023","2024","2025"):
    spend[y]={k["kind"]:round(k["million_kroner"]/1000,1) for k in O.spending_rows(r,y) if k["who"]=="all"}
    for o in O.occupation_rows(r,dr,y):
        q=occ.setdefault(o["id"],[o["title"],o["group_id"],{}]);q[2][y]=[round((o["state_million_kroner"]+o["local_million_kroner"])/1000,2),round(o["state_full_time"]+o["local_full_time"]),round(o["state_million_kroner"]/1000,2)]
adm={y:round(sum(v[2][y][0] for v in occ.values() if y in v[2] and v[1] in("sak","ledelse","stotte")),1) for y in spend};print(adm,spend["2025"])
eu=[[a["designation"],a["subject"],day(a["adopted"]),"https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:"+a["celex"],[ix[x] for x in a["documents"] if x in ix]] for a in L("eu_changes")["acts"]]
bills=[[b.get("title") or b.get("short_title"),b["documents"][0]["url"] if b["documents"] else None,[ix[x] for x in (b.get("laws") or []) if isinstance(x,str) and x in ix]] for b in L("pending_bills")["bills"]];print(eu[0],bills[0])
out={"eu":eu,"bills":bills,"dep":[re.sub("departementet","",m).replace("Statsministerens kontor","Statsministeren").strip() for m in p["ministries"]],"docs":docs,"links":p["links"],"changes":C,"coming":F,"money":money,"services":sv,"stack":stack,"occ":[[k,*v] for k,v in occ.items()],"spend":spend,"groups":{k:[a,b] for k,(a,b) in O.GROUPS.items()}}
json.dump(out,open(S+"/ws/data.json","w"),ensure_ascii=False,separators=(",",":"));import os;print(os.path.getsize(S+"/ws/data.json"))
