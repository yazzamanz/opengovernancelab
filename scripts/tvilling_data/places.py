import os
import json,re,collections,urllib.request as u
S=os.environ["TVILLING_WORK"];D=S+"/exoh/data/"
d=json.load(open(S+"/ws/data.json"));K=d["kom"]["rows"]
docs=json.load(open(D+"documents.json"));L=docs if isinstance(docs,list) else next(v for v in docs.values() if isinstance(v,list));
full={x[0].split(":",1)[1]:x[3] for x in L}
now={}
for f in __import__("glob").glob(D+"kommune/*.json"):
    k=json.load(open(f))
    for n in k["region_name"].split(" - "): now[n]=k["region_code"]
ch=json.load(u.urlopen("https://data.ssb.no/api/klass/v1/classifications/131/changes.json?from=1994-01-01&to=2027-01-01"))["codeChanges"]
nxt=collections.defaultdict(set);cn={}
for c in ch: nxt[c["oldCode"]].add(c["newCode"]);cn.setdefault(c["oldName"].split(" - ")[0],set()).add(c["oldCode"])
live={r[0] for r in K}
def ends(c,seen=()):
    if c in live:return{c}
    return set().union(*[ends(n,(*seen,c)) for n in nxt.get(c,()) if n not in seen] or [set()])
old={n:set().union(*[ends(c) for c in cs]) for n,cs in cn.items() if n not in now};old={n:v for n,v in old.items() if v and len({c[:2] for c in v})==1}   # a name that two kommuner in different fylker have had, says nothing for sure
fy={"Oslo":["03"],"Rogaland":["11"],"Møre og Romsdal":["15"],"Nordland":["18"],"Østfold":["31"],"Akershus":["32"],"Buskerud":["33"],"Innlandet":["34"],"Vestfold":["39"],"Telemark":["40"],"Agder":["42"],"Vestland":["46"],"Trøndelag":["50"],"Troms":["55"],"Finnmark":["56"],"Hedmark":["34"],"Oppland":["34"],"Hordaland":["46"],"Sogn og Fjordane":["46"],"Aust-Agder":["42"],"Vest-Agder":["42"],"Sør-Trøndelag":["50"],"Nord-Trøndelag":["50"]}

import sqlite3,glob
db=sqlite3.connect(glob.glob(S+"/nbwoh/served/*.sqlite")[0]);ko=[r[0] for r in K];kx={c:i for i,c in enumerate(ko)};di={("law:" if x[1]==0 else "forskrift:")+x[4]:i for i,x in enumerate(d["docs"]) if x[1]<2}
N="(?:"+"|".join(sorted(map(re.escape,[*now,*old]),key=len,reverse=True))+")";F="(?:"+"|".join(sorted(map(re.escape,fy),key=len,reverse=True))+")"
# only where the words say that it is a kommune or a fylke: "Alta kommune", "Meldal og Oppdal kommuner", "kommunene Røros, Tydal og Holtålen", "Finnmark fylke"
LI=lambda X:X+r"(?:(?:, | og | eller |, og )"+X+")*"
pat=[(re.compile(r"(?<![\wæøåÆØÅ-])("+LI(N)+r")(?: herreds)? (?:kommune|kommuner|kommunar)(?![\wæøå])"),"k"),(re.compile(r"kommun(?:ene|ane) ("+LI(N)+r")(?![\wæøåÆØÅ-])"),"k"),(re.compile(r"(?<![\wæøåÆØÅ-])("+LI(F)+r") (?:fylke|fylker|fylkeskommune|fylkeskommuner)(?![\wæøå])"),"f"),(re.compile(r"fylk(?:ene|a) ("+LI(F)+r")(?![\wæøåÆØÅ-])"),"f"),(re.compile(r"i (Finnmark|Troms|Nordland)(?![\wæøåÆØÅ-])(?! og Troms fylkesting)"),"f")]
nk=re.compile(N);nf=re.compile(F);nam=collections.defaultdict(dict);cnt=collections.Counter()
for sid,doc,no,tx in db.execute("select id,document_id,number,text from section where text like '%kommun%' or text like '%fylke%' or text like '% i Finnmark%' or text like '% i Troms%' or text like '% i Nordland%'"):
    if doc not in di: continue
    for p,k in pat:
        for m in p.finditer(tx or ""):
            if k=="k": c=set().union(*[{now[x]} if x in now else old[x] for x in nk.findall(m[1])] or [set()])
            else: c={r for r in ko if r[:2] in {q for x in nf.findall(m[1]) for q in fy[x]}}
            for x in c: nam[di[doc]].setdefault(kx[x],no)
            cnt[k]+=1
print("national documents that name a place",len(nam),cnt);big=sorted(nam,key=lambda i:-len(nam[i]));print([(d["docs"][i][0][:60],len(nam[i]),[(K[a][1],b) for a,b in list(nam[i].items())[:3]]) for i in random.sample(big,9)] if (random:=__import__("random")) else 0)
loc=collections.defaultdict(collections.Counter);ye=collections.defaultdict(collections.Counter);print([r[1] for r in db.execute("pragma table_info(local_regulation)")],[r[1] for r in db.execute("pragma table_info(local_regulation_basis)")])
reg={r[0]:(r[1],r[2]) for r in db.execute("select id,kommune_code,date from local_regulation where kommune_code is not null")};allr=db.execute("select count(*) from local_regulation").fetchone()[0]
for i,(c,dt) in reg.items():
    if c in kx: ye[kx[c]][dt[:4]]+=1
for r,doc in set(db.execute("select regulation_id,document_id from local_regulation_basis")):
    if r in reg and doc in di and reg[r][0] in kx: loc[di[doc]][kx[reg[r][0]]]+=1
print("local",allr,"with a kommune",len(reg),"national documents used",len(loc),[(d["docs"][i][0][:40],sum(c.values()),len(c)) for i,c in sorted(loc.items(),key=lambda z:-sum(z[1].values()))[:6]])
years=sorted({y for c in ye.values() for y in c});print(years[0],years[-1],collections.Counter(y for c in ye.values() for y in c.elements() if y>="2014"))
sp=json.load(open(D+"kommune_spending.json"));kf=json.load(open(D+"kostra_functions.json"));kf=kf if isinstance(kf,list) else next(v for v in kf.values() if isinstance(v,list));lab={x["code"]:x["label"] for x in kf};order=[k[0] for k in sp["kommuner"]];ppl=[k[2] for k in sp["kommuner"]]
fn=[]
for code,v in sp["functions"].items():
    m=dict(zip(order,zip(v,ppl)));fn.append([code,lab.get(code,code),[None if m.get(c,(None,))[0] is None else round(m[c][0]*1000/m[c][1]) for c in ko]])
gr=[]
for c in ko:
    g=json.load(open(D+"kommune/"+c+".json"))["state_grants"];gr.append(g["rammetilskudd"])
print(len(fn),[(f[0],f[1]) for f in fn],sum(gr)/1e6)
d["geo"]={"named":{i:list(x.items()) for i,x in nam.items()},"local":{i:[[a,b] for a,b in c.items()] for i,c in loc.items()},"year":[[sum(v for y,v in ye[i].items() if y<=str(Y)) for Y in range(2014,2027)] for i in range(len(ko))],"fn":fn,"grant":gr,"local_all":allr}
json.dump(d,open(S+"/ws/data.json","w"),ensure_ascii=False,separators=(",",":"));import os;print(os.path.getsize(S+"/ws/data.json"))
