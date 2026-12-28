# Places on the map: schools, kindergartens, fire stations and public shelters, from the open files their owners keep at Geonorge.
import re,json,glob,os
D=json.load(open('../ws/data.json'));K={r[0] for r in D["kom"]["rows"]}
def rows(d,tag):
    t=open(glob.glob(d+'/*.gml')[0],encoding='utf-8').read()
    for m in re.finditer(r'<app:%s gml.*?</app:%s>'%(tag,tag),t,re.S):
        s=m[0];g=lambda k:(re.search('<app:%s>([^<]*)'%k,s) or [0,None])[1];x,y=(re.search(r'<gml:pos>([^<]*)',s)[1]).split()[:2];yield g,round(float(x)),round(float(y))
n=lambda v:int(v) if v and v.isdigit() else None
import html
h=lambda s:html.unescape(s or "").strip()
S=[[h(g("skolenavn")),x,y,g("kommunenummer"),n(g("antallElever")),n(g("antallAnsatte")),(g("lavesteTrinn") or "?")+"–"+(g("høyesteTrinn") or "?"),g("eierforhold"),0] for g,x,y in rows("Grunnskoler","Grunnskole") if g("iDrift")!="false"]
V=[[h(g("skolenavn")),x,y,g("kommunenummer"),n(g("antallElever")),n(g("antallAnsatte")),"Videregående",g("eierforhold"),1] for g,x,y in rows("Videregaendeskoler","VideregåendeSkole") if g("iDrift")!="false"]
# A family kindergarten is somebody's home and may carry a person's name: it is on the map without its name.
B=[]
for g,x,y in rows("Barnehager","Barnehage"):
    fam=g("barnehagetype")=="Familiebarnehage" or "familieb" in (g("barnehagenavn") or "").lower()
    if fam:x,y=round(x,-2),round(y,-2)
    B.append(["Familiebarnehage" if fam else h(g("barnehagenavn")),x,y,g("kommunenummer"),None if fam else n(g("antallBarn")),None if fam else n(g("antallAnsatte")),{"OrdinærBarnehage":"Barnehage","ÅpenBarnehage":"Åpen barnehage"}.get(g("barnehagetype"),"Familiebarnehage" if fam else "Barnehage"),g("eierforhold")])
R=[[h(g("brannstasjon")),x,y,h(g("brannvesen")),g("stasjonstype")] for g,x,y in rows("Brannstasjoner","Brannstasjon")]
T=[[h(g("adresse")) or "Tilfluktsrom",x,y,n(g("plasser"))] for g,x,y in rows("TilfluktsromOffentlige","Tilfluktsrom")]
for k,v in(("skole",S+V),("bhg",B),("brann",R),("tilf",T)):
    json.dump(v,open('../ws/lag-%s.json'%k,'w'),ensure_ascii=False,separators=(",",":"));print(k,len(v),os.path.getsize('../ws/lag-%s.json'%k),v[:2])
print(sum(1 for r in S+V+B if r[3] not in K),[r[0] for r in B if re.search(r"\b(v/|ENK)\b",r[0])][:10],sum(1 for r in S if r[3]=="1103"),sum(1 for r in B if r[3]=="1103"))
