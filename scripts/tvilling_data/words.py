# How many words each law and regulation has, and which of the guidance documents are circulars (rundskriv) by their publisher's own type or name.
import json,re,glob
D=json.load(open("data.json"));IX={("f" if d[1] else "l")+d[4]:i for i,d in enumerate(D["docs"]) if d[1]<2};wc=[0]*len(D["docs"]);W=re.compile(r"[^\W\d_]+(?:[-’'][^\W\d_]+)*")
for p in glob.glob("t-*.json"):
    for k,d in json.load(open(p)).items():
        if k in IX:wc[IX[k]]=sum(len(W.findall((s[1] or "")+" "+(s[2] or ""))) for s in d["s"])
P={n["id"]:n for n in json.load(open("../exne/data/pyramid.json"))["nodes"] if n["t"]=="guidance"}
ru=[i for i,d in enumerate(D["docs"]) if d[1]==2 and "undskriv" in (P[d[4]].get("kind") or "")+d[0]]
D["wc"]=wc;D["rund"]=ru;json.dump(D,open("data.json","w"),ensure_ascii=False,separators=(",",":"))
L=[w for w,d in zip(wc,D["docs"]) if d[1]<2];print(sum(L),len(ru),"without words",L.count(0),sorted(zip(wc,[d[0] for d in D["docs"]]))[-3:])
