# Which Norwegian laws and regulations refer to EU acts of each year: [doc, number of acts], for the flow from the EU in the pictures. The year is the act's own (CELEX).
import json,re
from collections import Counter
X="../exne/data/";J=lambda p:json.load(open(p));D=J("data.json");IX={("law:" if d[1]==0 else "forskrift:" if d[1]==1 else "")+d[4]:i for i,d in enumerate(D["docs"])};LL=[x[0] for x in J(X+"documents.json")];Y={}
for c,v in J(X+"eu_acts.json").items():
    m=re.match(r"^3(\d{4})([a-z*])(\d+)\*?$",c)
    if not m or not 2005<=int(m[1])<=2026:continue
    for i in {x[0] for x in v}:
        if LL[i] in IX:Y.setdefault(int(m[1]),Counter())[IX[LL[i]]]+=1
O=J("org.json");O["ef"]={y:sorted(c.items()) for y,c in Y.items()};json.dump(O,open("org.json","w"),ensure_ascii=False,separators=(",",":"));print({y:(len(c),sum(c.values())) for y,c in sorted(Y.items())})
