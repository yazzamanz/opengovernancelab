# Changes before 2014, read from the notes under each section: the day is the day the act was passed. data.json then covers twenty years.
import json,glob,datetime as dt
D=json.load(open("data.json"));T0=dt.date(2014,1,1);day=lambda s:(dt.date.fromisoformat(s)-T0).days
IX={("f" if d[1] else "l")+d[4]:i for i,d in enumerate(D["docs"]) if d[1]<2};lo=day("2006-12-29");keep=[c for c in D["changes"] if c[0]>=0];new=[]
for p in glob.glob("t-*.json"):
    for k,d in json.load(open(p)).items():
        i=IX.get(k)
        for h in d["h"] if i is not None else []:
            try:x=day(h[0])
            except Exception:continue
            if lo<=x<0:new.append([x,i,h[1].replace("/",":",1),0 if h[1].startswith("lov/") else 1,0])
D["changes"]=sorted(new,key=lambda c:c[0])+keep;json.dump(D,open("data.json","w"),ensure_ascii=False,separators=(",",":"));print(len(new),len(keep))
