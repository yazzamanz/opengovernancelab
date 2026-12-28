import os
import json,urllib.request as u,itertools
S=os.environ["TVILLING_WORK"]+"/ws/";d=json.load(open(S+"data.json"));ko=[r[0] for r in d["kom"]["rows"]]
q={"KOKkommuneregion0000":ko,"KOKfunksjon0000":["120"],"KOKart0000":["AGD2"],"ContentsCode":["KOSbelopinnbygge0000"],"Tid":[str(y) for y in range(2020,2026)]}
r=json.load(u.urlopen(u.Request("https://data.ssb.no/api/v0/no/table/12362",json.dumps({"query":[{"code":c,"selection":{"filter":"item","values":v}} for c,v in q.items()],"response":{"format":"json-stat2"}}).encode(),{"Content-Type":"application/json"})))
ks=[sorted(r["dimension"][x]["category"]["index"],key=r["dimension"][x]["category"]["index"].get) for x in r["id"]];o={}
for k,v in zip(itertools.product(*ks),r["value"]):
    c=dict(zip(r["id"],k))
    if v is not None:o.setdefault(c["KOKkommuneregion0000"],{})[c["Tid"]]=round(v)
d["kom"]["m"]["adm"]=o;print(len(o),o.get("1103"),sorted(x["2025"] for x in o.values() if "2025" in x)[::60]);json.dump(d,open(S+"data.json","w"),ensure_ascii=False,separators=(",",":"))
