# The work surface for one kommune: for each of 18 topics its figures over five years beside kommuner of the same size, what the council decides, ways to go, and what lies ahead.
import json,glob,os
from collections import defaultdict
X="../exne/data/";J=lambda p:json.load(open(p));D=J("data.json");K=J("kom.json");IX={("law:" if d[1]==0 else "forskrift:")+d[4]:i for i,d in enumerate(D["docs"]) if d[1]<2};T=J(X+"topics.json")
def cl(c):return [c["text"],[[IX[s["document_id"]],s["section_number"]] for s in c["sections"] if s["document_id"] in IX]]
PL=["lowest","low","middle","high","highest"]
AREA={"Skole og SFO":["Skole og SFO","Voksenopplæring og videregående"],"Barnehage":["Barnehage"],"Eldre og omsorg":["Helse og omsorg"],"Helse":["Helse og omsorg","Miljø og helsevern"],"Barnevern":["Barnevern","Barn, unge og familie"],"Sosialhjelp og bolig":["Sosiale tjenester og bolig"],"Integrering":["Integrering"],"Plan og byggesak":["Plan, bygg og eiendom"],"Næring og arbeid":["Næring og bevilling"],"Vei og trafikk":["Vei, parkering og transport"],"Vann, avløp og avfall":["Vann, avløp og avfall"],"Klima og natur":["Landbruk, vilt og natur"],"Kultur og fritid":["Kultur, idrett og frivillighet"],"Beredskap og brann":["Brann og beredskap"],"Økonomi og gjeld":["Faktura og digitale tjenester","Eiendomsskatt"],"Befolkning og levekår":["Demokrati og innsyn","Gravferd og vigsel"]}
OUTL={"fh-low-income-children":0,"fh-bullying":1,"fh-loneliness":4,"fh-mental-health-young":4,"fh-flu-vaccine":4,"fh-neet":9,"fh-living-alone-75":3,"fh-meeting-places":13}
fig={f[0]:k for k,f in enumerate(K["fig"])};tp=[];fx={};areas={s[1] for s in D["services"]};ids=[]
for t in T["topics"]:
    assert all(a in areas for a in AREA.get(t["label"],[])),t["label"]
    for f in t["figures"]:
        a=f["ask"] or {};ids.append(f["id"]);fx[f["id"]]={"c":f["country"],"s":[[s[q] for q in("tenth","quarter","median","three_quarters","nine_tenths","kommuner")] if (s:=next((z for z in f["sizes"] if z["size"]==g and z["median"] is not None and z["quarter"] is not None),None)) else None for g in range(5)],"y":[y for y in("2021","2022","2023","2024","2025")],"cy":[(f["country_years"] or {}).get(y) for y in("2021","2022","2023","2024","2025")],"u":f["exact"],"h":[cl(c) for c in a["high"]["claims"]] if a.get("high") else None,"l":[cl(c) for c in a["low"]["claims"]] if a.get("low") else None}
    tp.append({"id":t["id"],"n":t["label"],"cov":t["covers"],"dec":[cl(c) for c in t["decides"]["claims"]],"mark":t["decides"]["mark"],"ways":[[[cl(c) for c in w[q]] for q in("what","for","against")]+[w["mark"]] for w in t["ways"]],"laws":[IX[l["id"]] for l in t["laws"] if l["id"] in IX],"f":[f["id"] for f in t["figures"]],"area":AREA.get(t["label"],[])})
assert set(ids)==set(fig),set(ids)^set(fig)
ol={};P=defaultdict(dict)
for p in glob.glob(X+"kommune_topics/*.json"):
    q=J(p);c=q["region_code"];m=J(X+"kommune/%s.json"%c);o=[]
    for r in m["outlook"]:
        F=r["figures"] or [];z=F[-1] if F else None
        if not z:continue
        i=r["id"];ol.setdefault(i,[r["label"],r["basis"],OUTL.get(i,12 if i.startswith("climate") else 14 if i.startswith("dsb") else 0),r.get("note"),r.get("page"),r.get("publisher"),{"prosent":"%","cm":"cm","per 1 000":"per 1 000"}.get(r.get("unit"),r.get("unit") or ""),next(([IX[t["document_id"]],t["section_number"]] for t in r["ties"] if t["kind"]=="law" and t["document_id"] in IX),None)])
        cn=(r["country"] or [None])[-1];o.append([i,z["text"] if z["text"] is not None else z["value"],z["period"],cn[1] if cn else None,z["url"]])
    g=m["state_grants"] or {};b=(m["buildings"] or [None])[-1]
    P[c[:2]][c]={"z":q["size"],"f":{i:[PL.index(v["place"]) if v["place"] in PL else -1,PL.index(v["place_before"]) if v["place_before"] in PL else -1,[v["years"].get(y) for y in("2021","2022","2023","2024","2025")],int(bool(v["doubtful"])),v["value"]] for i,v in q["figures"].items()},"o":o,"g":[g.get("rammetilskudd"),g.get("change"),g.get("per_resident"),g.get("page_url")],"rb":bool((m["robek"] or {}).get("listed")),"b":[b["year"],b["owned_m2"],b["maintenance_per_m2"],b["maintenance_per_m2_without_oslo"]] if b else None}
json.dump({"t":tp,"f":fx,"o":ol,"z":T["sizes"]},open("km.json","w"),ensure_ascii=False,separators=(",",":"))
for k,v in P.items():json.dump(v,open("km-%s.json"%k,"w"),ensure_ascii=False,separators=(",",":"))
print(os.path.getsize("km.json"),{k:os.path.getsize("km-%s.json"%k) for k in P},len(ol),sum(len(v) for v in P.values()));print({i:v[4:] for i,v in ol.items()});print(P["11"]["1103"]["o"][:6],P["11"]["1103"]["g"],P["11"]["1103"]["b"])
