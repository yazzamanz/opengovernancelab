import os
import re,json,math,collections,sys
S=os.environ["TVILLING_WORK"];D=S+"/geo/n1000/Basisdata_0000_Norge_25833_N1000%s_GML.gml"
sys.setrecursionlimit(10000)
cache={}
def feats(f,t):
    if f not in cache: cache[f]=open(D%f,encoding="utf-8").read()
    return re.findall(r"<app:%s gml:id.*?</app:%s>"%(t,t),cache[f],re.S)
def lists(x): 
    o=[]
    for p in re.findall(r"<gml:posList[^>]*>([^<]+)",x):
        v=p.split();o.append([(round(float(v[i])),round(float(v[i+1]))) for i in range(0,len(v)-1,2)])
    return o
tag=lambda x,k:(re.search(r"<app:%s>([^<]+)"%k,x) or [0,None])[1]
def simp(P,tol):
    if len(P)<3:return P
    keep={0,len(P)-1};st=[(0,len(P)-1)]
    while st:
        a,b=st.pop();ax,ay=P[a];bx,by=P[b];dx,dy=bx-ax,by-ay;L=math.hypot(dx,dy);m=0;k=None
        for i in range(a+1,b):
            d=abs((P[i][0]-ax)*dy-(P[i][1]-ay)*dx)/L if L else math.hypot(P[i][0]-ax,P[i][1]-ay)
            if d>m:m,k=d,i
        if m>tol:keep.add(k);st+=[(a,k),(k,b)]
    return[P[i] for i in sorted(keep)]
ar=lambda r:abs(sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(r,r[1:])))/2
def ring(r,tol): m=len(r)//2;return simp(r[:m+1],tol)[:-1]+simp(r[m:],tol)
def dissolve(polys,tol,least):
    C=collections.Counter()
    for r in polys:
        for a,b in zip(r,r[1:]):
            if a!=b:C[(a,b) if a<b else(b,a)]+=1
    nb=collections.defaultdict(list)
    for(a,b),n in C.items():
        if n%2:nb[a].append(b);nb[b].append(a)
    used=set();out=[]
    for s in list(nb):
        for t in nb[s]:
            if((s,t) if s<t else(t,s)) in used:continue
            R=[s];cur=s;nx=t
            while True:
                used.add((cur,nx) if cur<nx else(nx,cur));R.append(nx);cur=nx
                if cur==s:break
                o=[z for z in nb[cur] if((cur,z) if cur<z else(z,cur)) not in used]
                if not o:break
                nx=o[0]
            if R[0]==R[-1] and ar(R)>least:out.append(ring(R,tol))
    return out
def chain(L):
    ends=collections.defaultdict(list)
    for i,l in enumerate(L):ends[l[0]].append(i);ends[l[-1]].append(i)
    used=set();o=[]
    for i,l in enumerate(L):
        if i in used:continue
        used.add(i);l=list(l)
        for _ in(0,1):
            while True:
                n=[j for j in ends[l[-1]] if j not in used]
                if len(ends[l[-1]])!=2 or not n:break
                j=n[0];used.add(j);q=L[j];l+=q[1:] if q[0]==l[-1] else q[::-1][1:]
            l.reverse()
        o.append(simp(l,130))
    return o
chain0=chain
def pack(r):
    o=[r[0][0],r[0][1]]
    for a,b in zip(r,r[1:]):o+=[b[0]-a[0],b[1]-a[1]]
    return o
B={}
sea=[r for x in feats("Arealdekke","Havflate") for r in lists(x)];B["sea"]=dissolve(sea,110,60000)
H=[(int(tag(x,"minhøyde")),lists(x)) for x in feats("Hoyde","Høydelag")]
for lo in(600,1200,1800): B["h%d"%lo]=dissolve([r for m,l in H if m>=lo for r in l],350,1.2e6)
B["coast"]=[simp(l,110) for l in chain0([l for x in feats("Arealdekke","Kystkontur") for l in lists(x)])]
lakes=[lists(x) for x in feats("Arealdekke","Innsjø")]+[lists(x) for x in feats("Arealdekke","Elv")];B["lakes"]=[ring(r,90) for l in lakes if ar(l[0])>8e5 for r in l if ar(r)>1e5]
B["ice"]=[ring(r,200) for x in feats("Arealdekke","SnøIsbre") for r in lists(x) if ar(r)>5e5]
B["built"]=[ring(r,120) for x in feats("Arealdekke","Tettbebyggelse") for r in lists(x) if ar(r)>4e5]
rd=collections.defaultdict(list)
for x in feats("Samferdsel","Veglenke"):
    k=re.search(r"<app:vegkategori>(\w)",x)
    if k and k[1] in"ER": rd[k[1]]+=lists(x)
B["E"]=chain(rd["E"]);B["R"]=chain(rd["R"]);B["rail"]=chain([l for x in feats("Samferdsel","Bane") for l in lists(x)])
B["fy"]=chain([l for x in feats("AdministrativeOmrader","Fylkesgrense") for l in lists(x)]);B["kg"]=chain([l for x in feats("AdministrativeOmrader","Kommunegrense") for l in lists(x)])
# neighbours, for bearings: Natural Earth, public domain
T=json.load(open(S+"/geo/package/countries-10m.json"));sx,sy=T["transform"]["scale"];tx,ty=T["transform"]["translate"];arcs=[]
for a in T["arcs"]:
    x=y=0;o=[]
    for p in a:x+=p[0];y+=p[1];o.append((x*sx+tx,y*sy+ty))
    arcs.append(o)
src=open("kom.py").read();i=src.index("import math\ndef utm");exec(src[i:src.index("print(\"Oslo")])
box=(3.,56.8,34.5,71.6)
def clip(P):
    for ax,s,v in((0,1,box[0]),(0,-1,box[2]),(1,1,box[1]),(1,-1,box[3])):
        o=[]
        for a,b in zip(P,P[1:]+P[:1]):
            ia,ib=s*(a[ax]-v)>=0,s*(b[ax]-v)>=0
            if ia:o.append(a)
            if ia!=ib:t=(v-a[ax])/(b[ax]-a[ax]);o.append((a[0]+t*(b[0]-a[0]),a[1]+t*(b[1]-a[1])))
        P=o
        if not P:return P
    return P
B["near"]=[]
for g in T["objects"]["countries"]["geometries"]:
    if g.get("id") in("752","246","643","208","233"):
        for poly in([g["arcs"]] if g["type"]=="Polygon" else g["arcs"]):
            P=[]
            for a in poly[0]:q=arcs[a] if a>=0 else arcs[~a][::-1];P+=q if not P else q[1:]
            if g["id"]=="643": P=[(x+360 if x<-20 else x,y) for x,y in P]
            P=clip(P)
            if len(P)>3:
                Q=[]
                for a,b in zip(P,P[1:]+P[:1]):
                    n=max(1,int(abs(a[0]-b[0])+abs(a[1]-b[1])));Q+=[tuple(round(v) for v in utm(a[0]+(b[0]-a[0])*j/n,a[1]+(b[1]-a[1])*j/n)) for j in range(n)]
                Q.append(Q[0])
                if ar(Q)>5e7:B["near"].append(ring(Q,700))
# names, with the kommune they lie in, so that the largest come first
m=json.load(open("map.json"));KP={}
for c,R in m["k"].items():
    o=[]
    for r in R:
        x,y=r[0],r[1];q=[(x,y)]
        for i in range(2,len(r),2):x+=r[i];y+=r[i+1];q.append((x,y))
        o.append(q)
    KP[c]=(o,min(a for r in o for a,_ in r),min(b for r in o for _,b in r),max(a for r in o for a,_ in r),max(b for r in o for _,b in r))
def inside(x,y):
    for c,(R,a,b,e,f) in KP.items():
        if a<=x<=e and b<=y<=f:
            h=False
            for r in R:
                for(p,q),(s,t) in zip(r,r[1:]):
                    if(q>y)!=(t>y) and x<(s-p)*(y-q)/(t-q)+p:h=not h
            if h:return c
d=json.load(open("data.json"));pop={r[0]:r[3] for r in d["kom"]["rows"]};kn={r[0]:r[1] for r in d["kom"]["rows"]}
G={"by":0,"tettsted":1,"tettbebyggelse":1,"bydel":2,"bygdelagBygd":2,"fjord":3,"havområde":3,"fjellområde":4,"vidde":4,"dalføre":4,"landskapsområde":4,"øyISjø":5,"øygruppeISjø":5,"isbre":4,"innsjø":3,"flyplass":6}
N=[];seen=set()
for x in feats("Stedsnavn","StedsnavnTekst"):
    k=tag(x,"navneobjekttype")
    if k not in G:continue
    n=tag(x,"fulltekst") or tag(x,"streng");l=lists(x)[0];X=sum(p[0] for p in l)//len(l);Y=sum(p[1] for p in l)//len(l)
    if tag(x,"språk") not in(None,"norsk") and k=="by" and n not in kn.values():continue
    if(n,X//9000,Y//9000) in seen:continue
    seen.add((n,X//9000,Y//9000));c=inside(X,Y) if G[k]<3 else None;w=0
    if G[k]<3:w=(pop.get(c,0) if n==kn.get(c) else pop.get(c,0)//(4 if k=="by" else 14))
    N.append([n.replace("&amp;","&"),X,Y,G[k],w,c])
N.sort(key=lambda z:(-z[4],z[3]));print(len(N),[(n[0],n[4]) for n in N[:32]])
print({k:(len(v),sum(map(len,v))) for k,v in B.items()})
json.dump({k:[pack(r) for r in v] for k,v in B.items()}|{"names":N},open("base.json","w"),ensure_ascii=False,separators=(",",":"));import os;print(os.path.getsize("base.json"))
