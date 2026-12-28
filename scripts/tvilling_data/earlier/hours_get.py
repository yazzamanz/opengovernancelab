import json,urllib.request
def ask(t,sel):
    q={"query":[{"code":k,"selection":{"filter":"all" if v==["*"] else "item","values":v}} for k,v in sel.items()],"response":{"format":"json-stat2"}}
    r=urllib.request.Request(f"https://data.ssb.no/api/v0/no/table/{t}",json.dumps(q).encode(),{"Content-Type":"application/json"})
    d=json.load(urllib.request.urlopen(r,timeout=90)); 
    import itertools
    ids=d["id"];cats=[sorted(d["dimension"][i]["category"]["index"],key=d["dimension"][i]["category"]["index"].get) for i in ids]
    return {k:v for k,v in zip(itertools.product(*cats),d["value"])},ids,d.get("updated")
N="nr23_6 nr23_6fn pub2X01_02 pub2X03 pub2X05 nr2X06_09 nr23ind pub2X10_12 pub2X35 pub2X36_39 pub2X41_43 pub2X45_47 pub2X49B pub2X50A pub2X49A_52 pub2X53 pub2X55_56 pub2X58_63 pub2X64_66 pub2X68A pub2X68B pub2X69_75 pub2X77_82 pub2X84 pub2X85 pub2X86_88 pub2X90_97 A38NP2X86 A38NP2X87_88 A64NP2X03B A64NP2X01".split()
h,i,u=ask("09174",{"NACE":N,"ContentsCode":["Timeverk"],"Tid":["*"]});print(i,u)
p,i2,_=ask("09170",{"NACE":N,"ContentsCode":["Prob","LOKO","Prob2","BNPB","BNPB2"],"Tid":["*"]});print(i2)
m=json.load(urllib.request.urlopen("https://data.ssb.no/api/v0/no/table/05803"));print(m["variables"][0]["values"],m["variables"][0]["valueTexts"])
pop,i3,_=ask("05803",{"ContentsCode":["Personer1"] if "Personer1" in m["variables"][0]["values"] else [m["variables"][0]["values"][0]],"Tid":["*"]})
P={k[i3.index("Tid")]:v for k,v in pop.items()}
json.dump({"h":{"|".join(k):v for k,v in h.items()},"p":{"|".join(k):v for k,v in p.items()},"pop":P,"updated":u},open("raw.json","w"))
H=lambda n,y:h[(n,"Timeverk",str(y))]
for n in N:
    print(n,[H(n,y) for y in(1970,1980,1990,2000,2010,2025)],[p.get((n,"Prob2",str(y))) for y in(1970,2025)], 'wage/prod',[round(p[(n,"LOKO",str(y))]/p[(n,"Prob",str(y))],2) if p.get((n,"Prob",str(y))) else None for y in (1970,2023,2025)])
print({y:P.get(str(y)) for y in(1970,2025,2026)})
parts=[n for n in N if n not in("nr23_6","nr23_6fn","pub2X10_12","A38NP2X86","A38NP2X87_88","A64NP2X03B","A64NP2X01")]
print([ (y,round(sum(H(n,y) or 0 for n in parts),1),H("nr23_6",y)) for y in (1970,2000,2025)])
