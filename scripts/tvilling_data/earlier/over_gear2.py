import json,collections as C
d=json.load(open("gear.json"));o=[];S=50000;tot=C.Counter();left=0
Y=C.Counter()
for k,v in d["cells"].items():
    if not v:continue
    x,y=map(int,k.split(","));g=C.Counter();m=C.Counter()
    for r in v:g[r[0]]+=r[3];m[r[2]]+=r[3];Y[r[1],r[2]]+=r[3]
    tot.update(g);o.append([x+S//2,y+S//2,[[a,b] for a,b in g.most_common()],[m[i] for i in range(1,13)]])
json.dump({"s":S,"total":1071717,"c":o},open("../ws/lag-gear.json","w"),ensure_ascii=False,separators=(",",":"));print(len(d["cells"]),"cells",len(o),"used",sum(tot.values()),tot.most_common(12),sorted(Y)[0],sorted(Y)[-1])
