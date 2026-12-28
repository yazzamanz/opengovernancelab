import os
import json,re
S=os.environ["TVILLING_WORK"]+"/";g=lambda f:(lambda d:d.get("data",d) if isinstance(d,dict) else d)(json.load(open(S+"exne/data/"+f)))
D=json.load(open("data.json"));DEP=D["dep"];dep=lambda n:next((i for i,x in enumerate(DEP) if n and n.lower().startswith(x.lower())),-1)
out={}
TY=["henvisning","navn","ordlyd","tall","instruks","logikk"]
R=g("rule_faults.json")
out["feil"]=[[x["title"],x["place"],TY.index(x["type"]),x["weight"],dep((x["responsible"] or [""])[0]),x["quote"],x["wrong_nb"],x["why_nb"],x["fix_nb"],(x["fix"] or {}).get("from"),(x["fix"] or {}).get("to"),x["url"],x["document_id"],x["source_kind"]] for x in R if x["state"]=="open"]
t=lambda s:re.sub(r"[^\W\d_]+",lambda m:m[0] if m[0].lower() not in("i","og","for","av","på","til","as","sf","hf") else m[0].lower(),s.title()) if s and s.isupper() else s
F=g("forms.json");F=F if isinstance(F,list) else next(v for v in F.values() if isinstance(v,list))
out["skjema"]=[[x["title"],(t(x["owner_name"]) or "Ikke oppgitt")[:1].upper()+(t(x["owner_name"]) or "Ikke oppgitt")[1:],x["hours_per_year"],x["submissions_per_year"],x["minutes_electronic"],x["paper_share_pct"],x["medium"],x["purpose"],x["register_page"],len(x["reuses"] or []),x["approved_on"],x["web_address"]] for x in F]
B=g("pending_bills.json");B=B if isinstance(B,list) else next(v for v in B.values() if isinstance(v,list))
out["bills"]=[[x["title"],x["reference"],[[e["code"],e["date"],e["step"]] for e in x["events"]],x["may_concern_kommuner"],x["url"],x["state"]] for x in B]
import glob
M=[]
for f in sorted(glob.glob(S+"exne/data/ministry/*.json")):
    m=json.load(open(f));m=m.get("data",m);n=(m.get("staff") or {}).get("ministry") or m["lines"][0]["ministry"];b=m["budget"];br=m.get("brief") or {}
    M.append({"d":dep(n),"n":n,"b":b["before"],"w":b["now"],"g":[[x["group"],x["before"],x["now"]] for x in b["groups"]],"c":[[c["chapter"],c["chapter_title"],c["before"],c["now"],c["url"]] for c in b["chapters"]],"f":(m.get("staff") or {}).get("fte") or {},
     "a":[[a["title"],a["document_url"],(a["conclusions"] or [{"text":""}])[0]["text"]] for a in m["audits"]],"h":(br.get("headline") or {}).get("text"),"on":br.get("edited_on") or br.get("written_on"),
     "k":[[q["title"],q["when"],(q.get("why") or {}).get("text",""),[[o["title"],o["field"],o["gives"],o["costs"]] for o in q["options"]]] for q in br.get("decisions",[])],"ap":b["apart"]})
out["dept"]=M;print([(m["d"],m["n"],len(m["c"]),len(m["k"]),len(m["a"])) for m in M])
s=g("simulator.json")
out["sim"]={"figures":[{"key":x["key"],"value":x["value"]} for x in s["figures"]],"assumptions":[{"title":a["title"],"text":a["text"],"values":[{"key":v["key"],"value":v["value"]} for v in a["values"]]} for a in s["assumptions"]],"ages":s["ages"],"weather":s["weather"],"fish":s["fish"],"budget":{"groups":s["budget"]["groups"]},"oil":{"forecast":s["oil"]["forecast"]},
 "plans":[{k:p[k] for k in("about","code","id","text","title","question")} for p in s["plans"]],"events":[{**{k:e[k] for k in("event","title","question","gains","loses","decide","year","spread")},"known":[[k["text"],[[l["words"],l["url"]] for l in k["links"]]] for k in e["known"]][:2]} for e in s["events"]]}
L=g("lab_cases.json")[0]
out["lab"]={"q":L["question"],"t":L["title"],"laws":[[l["document_short_title"] or l["document_title"],l["section_number"],l["section_title"],l["quote"],(l.get("change") or {}).get("words"),l["pro"],l["con"],l["effect"],l["protects"],l["document_id"],l["role"]] for l in L["laws"]]}
json.dump(out,open("six.json","w"),ensure_ascii=False,separators=(",",":"));print({k:len(json.dumps(v,ensure_ascii=False))//1024 for k,v in out.items()})
