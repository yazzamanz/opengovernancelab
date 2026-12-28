import json,time,sys,urllib.parse as U,threading
from q import get
from concurrent.futures import ThreadPoolExecutor as T
u="https://gis.fiskeridir.no/server/rest/services/"+U.quote("Yggdrasil/Faststående_redskap_klikkbar")+"/MapServer/0/query"
ST=json.dumps([{"statisticType":"count","onStatisticField":"objectid","outStatisticFieldName":"n"}])
def q(x,y,s,groups):
    a=dict(where="1=1",geometry=f"{x},{y},{x+s},{y+s}",geometryType="esriGeometryEnvelope",inSR=25833,spatialRel="esriSpatialRelIntersects",f="json",returnGeometry="false")
    a.update(dict(outStatistics=ST,groupByFieldsForStatistics="redskap,year,month") if groups else dict(returnCountOnly="true"))
    for t in range(3):
        try:
            r=get(u,**a)
            if"error" in r:raise ValueError(r["error"])
            return r
        except Exception as e:err=e;time.sleep(1+t)
    raise err
if __name__=="__main__":
    try:done=json.load(open("gear.json"))
    except Exception:done={"empty":[],"cells":{}}
    t0=time.time();B=200000;C=[(x,y) for x in range(-1000000,1600000,B) for y in range(6200000,9400000,B)];E=set(map(tuple,done["empty"]))
    C=[c for c in C if c not in E]
    with T(4) as p:
        r=list(p.map(lambda c:q(*c,B,0)["count"],C))
    full=[c for c,n in zip(C,r) if n];done["empty"]+=[c for c,n in zip(C,r) if not n]
    print(len(C),"blocks",len(full),"used",round(time.time()-t0),"s",flush=True)
    S=50000;K=[(x+i*S,y+j*S) for x,y in full for i in range(4) for j in range(4) if f"{x+i*S},{y+j*S}" not in done["cells"]]
    def f(c):
        if time.time()-t0>float(sys.argv[1]):return
        done["cells"][f"{c[0]},{c[1]}"]=[[a["attributes"][k] for k in("redskap","year","month","n")] for a in q(*c,S,1)["features"]]
    with T(4) as p:list(p.map(f,K))
    json.dump(done,open("gear.json","w"));left=sum(f"{c[0]},{c[1]}" not in done["cells"] for c in K);print("cells",len(done["cells"]),"left",left,round(time.time()-t0),"s, counted",sum(r[3] for v in done["cells"].values() for r in v))
