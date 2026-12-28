import json,urllib.request,os,re
from collections import defaultdict,Counter
P=json.load(open('kr.json'));codes=sorted({p[0] for p in P})
if not os.path.exists('pop.json'):
    out={}
    for a in range(0,len(codes),5000):
        q={"selection":[{"variableCode":"Region","valueCodes":codes[a:a+5000]},{"variableCode":"Alder","valueCodes":["*"]},{"variableCode":"ContentsCode","valueCodes":["Personer"]},{"variableCode":"Tid","valueCodes":["2026"]}]}
        r=urllib.request.Request("https://data.ssb.no/api/pxwebapi/v2/tables/04362/data?lang=no&outputFormat=json-stat2",json.dumps(q).encode(),{"Content-Type":"application/json","User-Agent":"open-data-reader"})
        try:d=json.load(urllib.request.urlopen(r,timeout=60))
        except urllib.error.HTTPError as e:print(e.code,e.read()[:400]);raise SystemExit
        R=list(d["dimension"]["Region"]["category"]["index"]);A=list(d["dimension"]["Alder"]["category"]["index"]);n=len(A);assert d["id"][0]=="Region",d["id"]
        for i,c in enumerate(R):out[c]=d["value"][i*n:(i+1)*n]
    json.dump([A,out],open('pop.json','w'))
A,pop=json.load(open('pop.json'));print(A,len(pop),sum(sum(x or 0 for x in v) for v in pop.values()),[c for c in codes if c not in pop][:5],len([c for c in codes if c not in pop]))
# thin the borders: keep every point where three areas or more meet, and thin each stretch between two such points once, for both sides
nb=defaultdict(set)
for p in P:
    for r in p[3]:
        for i in range(len(r)-1):nb[tuple(r[i])].add(tuple(r[i+1]));nb[tuple(r[i+1])].add(tuple(r[i]))
def dp(L,t):
    keep=[False]*len(L);keep[0]=keep[-1]=True;S=[(0,len(L)-1)]
    while S:
        a,b=S.pop()
        if b-a<2:continue
        x1,y1=L[a];x2,y2=L[b];dx,dy=x2-x1,y2-y1;n=(dx*dx+dy*dy)**.5;m=-1;k=-1
        for i in range(a+1,b):
            x,y=L[i];d=abs(dy*(x-x1)-dx*(y-y1))/n if n else ((x-x1)**2+(y-y1)**2)**.5
            if d>m:m,k=d,i
        if m>t:keep[k]=True;S+=[(a,k),(k,b)]
    return [q for q,z in zip(L,keep) if z]
memo={}
def thin(L,t):
    k=(L[0],L[-1],len(L),L[1] if len(L)>1 else None);rv=(L[-1],L[0],len(L),L[-2] if len(L)>1 else None)
    if k in memo:return memo[k]
    if rv in memo:return memo[rv][::-1]
    memo[k]=dp(L,t);return memo[k]
F=defaultdict(lambda:defaultdict(list));npt=0
for c,n,k,R in P:
    out=[];xs=[x for r in R for x,_ in r];ys=[y for r in R for _,y in r];size=max(max(xs)-min(xs),max(ys)-min(ys));t=22
    for r in R:
        r=[tuple(q) for q in r]
        if r[0]==r[-1]:r=r[:-1]
        if len(r)<4:continue
        J=[i for i,q in enumerate(r) if len(nb[q])>2]
        if not J:J=[0,len(r)//2]
        if len(J)==1:J.append((J[0]+len(r)//2)%len(r));J.sort()
        o=[]
        for a,b in zip(J,J[1:]+[J[0]+len(r)]):o+=thin([r[i%len(r)] for i in range(a,b+1)],t)[:-1]
        if len(o)>=3:
            z=[o[0][0],o[0][1]];x,y=o[0]
            for X,Y in o[1:]:z+=[X-x,Y-y];x,y=X,Y
            out.append(z);npt+=len(o)
    v=pop.get(c) or [None]*len(A);s=lambda *a:sum(v[A.index(q)] or 0 for q in a)
    F[k[:2]][k].append([n,c,[s(*A),s("00-05"),s("06-15"),s("67-69","70-79","080+"),s("080+")] if pop.get(c) else None,out])
tot=0
for f,v in F.items():
    p='../ws/krets-%s.json'%f;json.dump(v,open(p,'w'),ensure_ascii=False,separators=(",",":"));tot+=os.path.getsize(p)
print(npt,tot,{f:os.path.getsize('../ws/krets-%s.json'%f)//1024 for f in F},sum(len(v) for f in F.values() for v in f.values()));print([[x[0],x[2]] for x in F["11"]["1103"][:6]],len(F["11"]["1103"]),sum(x[2][0] for x in F["11"]["1103"] if x[2]))
