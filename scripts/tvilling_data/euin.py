# How many EU acts a Norwegian law or central regulation refers to, by the year in the act's own number (CELEX). A reference does not prove that the act is carried out.
import json,re
A=json.load(open("../exne/data/eu_acts.json"));S={}
for k in A:
    m=re.match(r"^3(\d{4})([a-z*])(\d+)\*?$",k)
    if m and 1957<int(m[1])<=2026:S.setdefault((int(m[1]),int(m[3])),set()).add(m[2])
n={}
for (y,_),t in S.items():n[y]=n.get(y,0)+max(1,len(t-{"*"}))
D=json.load(open("data.json"));D["euin"]=n;json.dump(D,open("data.json","w"),ensure_ascii=False,separators=(",",":"));print(sum(n.values()),sum(v for y,v in n.items() if y>=2017))
