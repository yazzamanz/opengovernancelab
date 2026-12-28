import os
# the neighbours again, wide enough to reach the edge of the picture
import json,math
src=open("base.py").read();a=src.index("def simp(");b=src.index("def dissolve(");exec(src[a:b])
i=src.index("# neighbours, for bearings");j=src.index("# names, with the kommune");S=os.environ["TVILLING_WORK"]
B=json.load(open("base.json"));old=len(json.dumps(B["near"]))
def pack_of():pass
code=src[i:j].replace("box=(3.,56.8,34.5,71.6)","box=(-14.,49.,74.,81.5)").replace('in("752","246","643","208","233")','in("752","246","643","208","233","276","616","428","440","112","826","528","804","372","056","203","352","234")').replace("ring(Q,700)","ring(Q,1500)").replace(">5e7",">2e8")
import re
exec(code)
L0=63
i0=src.index("def pack(r):");exec(src[i0:src.index("\njson.dump({k")].split("\nB[")[0].split("\n# ")[0]) if 0 else None
def pk(r):
    o=[r[0][0],r[0][1]]
    for p,q in zip(r,r[1:]):o+=[q[0]-p[0],q[1]-p[1]]
    return o
B["near"]=[pk(r) for r in B["near"]]
json.dump(B,open("base.json","w"),ensure_ascii=False,separators=(",",":"));print(old,len(json.dumps(B["near"])),len(B["near"]),type(B["near"][0]),str(B["near"][0])[:80])
