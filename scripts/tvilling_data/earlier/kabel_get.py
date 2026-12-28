import subprocess,json,time,concurrent.futures as F,os
def get(u):
    for k in range(3):
        r=subprocess.run(["curl","-sS","-m","100","-A","open-data-reader",u],capture_output=True,text=True)
        try:return json.loads(r.stdout)
        except Exception as e:err=(r.stdout[:200],r.stderr[:200]);time.sleep(4*(k+1))
    return {"err":err}
def yr(y):
    p=f"ec-{y}.json"
    if os.path.exists(p):return y,"have"
    d=get(f"https://api.energy-charts.info/cbpf?country=no&start={y}-01-01&end={y}-12-31")
    if "err" in d:return y,d
    json.dump(d,open(p,"w"));return y,len(d["unix_seconds"]),d["unix_seconds"][1]-d["unix_seconds"][0],[(c["name"],sum(x is not None for x in c["data"])) for c in d["countries"]]
with F.ThreadPoolExecutor(3) as ex:
    for r in ex.map(yr,range(2015,2027)):print(r)
d=get("https://api.energy-charts.info/v2/cbpf?country=no&start=2026-12-28&end=2026-12-28");print(str({k:v for k,v in d.items() if k not in("unix_seconds","countries","data")})[:600] if isinstance(d,dict) else 0)
ms=int(time.time()*1000)
for t in(ms,1609459200000,1483272000000,1420113600000):
    q=get(f"https://driftsdata.statnett.no/restapi/PhysicalFlowMap/GetFlow?Ticks={t}");print(t,len(q),[(x["OutAreaElspotId"],x["InAreaElspotId"],x["Value"]) for x in q if "NO" in x["OutAreaElspotId"]+x["InAreaElspotId"]][:20] if isinstance(q,list) else q)
