import json
k=json.load(open("../over/kraft.json"));ref=json.load(open("lag-ref.json"));ys=[int(y) for y in k["y"]];print(ys[:4])
for a,b in(("prod","ProdTotal"),("use","Bruttoforbruk"),("wind","VindKraft"),("water","VannKraft")):
    d=dict(zip(ys,k[b]));y0=next(y for y in ys if y>=1960 and d[y] is not None);ref[a]["y"]=y0;ref[a]["v"]=[None if d.get(y) is None else round(d[y]/1000,1) for y in range(y0,2026)];print(a,y0,len(ref[a]["v"]),ref[a]["v"][:3],ref[a]["v"][-1])
json.dump(ref,open("lag-ref.json","w"),ensure_ascii=False,separators=(",",":"))
