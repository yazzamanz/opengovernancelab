import os
import json
S=os.environ["TVILLING_WORK"]+"/";d=json.load(open(S+"exne/data/service_use.json"));d=d.get("data",d)
cuts=sorted({a["age_from"] for s in d["services"] for a in s["ages"]}|{(a["age_to"] or 104)+1 for s in d["services"] for a in s["ages"]}|{0,6,20,67,80});cuts=[c for c in cuts if c<105];n=len(cuts)
import bisect
B=[bisect.bisect_right(cuts,a)-1 for a in range(106)]
L=[json.loads(l) for l in open(S+"nbw/ssb/ssb_population_by_age.jsonl")]
print(len(cuts),cuts,{k:(v if not isinstance(v,(list,dict)) else type(v).__name__+str(len(v))) for k,v in L[0].items()},[{k:v for k,v in x.items() if not isinstance(v,(list,dict))} for x in L[1:4]])
json.dump([cuts,B],open("cuts.json","w"))
C={};alts=set()
for x in L[1:] if False else L:
    alts.add((x["series"],x["alternative"],x["alternative_label"],x["table"]))
print(alts)
main=[a for a in alts if a[0]!="registered"]
k={}
for x in L:
    if len(x["region_code"])!=4:continue
    if x["series"]=="registered" and "2026" in x["years"] or x["series"]!="registered" and x["alternative"] in(None,"MMMM","Personer","Personer1"):
        for y,v in x["years"].items():
            if not 2026<=int(y)<=2050:continue
            if x["series"]!="registered" and y=="2026":continue
            b=[0]*len(cuts)
            for a,q in enumerate(v):b[B[a]]+=q or 0
            k.setdefault(x["region_code"],{})[y]=b
rows={r[0] for r in json.load(open("data.json"))["kom"]["rows"]}
ok={c:[v[str(y)] for y in range(2026,2051)] for c,v in k.items() if c in rows and len(v)==25};print(len(ok),"of",len(rows),sum(map(sum,(v[0] for v in ok.values()))),sum(map(sum,(v[24] for v in ok.values()))))
json.dump({"cuts":cuts,"y":2026,"k":ok,"s":[{"id":s["service"],"n":s["title"],"one":s["kroner_for_one"],"many":s["many"],"what":s["what"],"links":[[l["words"],l["url"]] for l in s["links"]],"ages":[[a["age_from"],a["age_to"],a["users"]] for a in s["ages"]]} for s in d["services"]]},open("lag-folk.json","w"),ensure_ascii=False,separators=(",",":"));import os;print(os.path.getsize("lag-folk.json"))
