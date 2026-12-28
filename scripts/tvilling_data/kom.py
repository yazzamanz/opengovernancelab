# What the table can show for each kommune and each law, by theme: 93 figures from SSB and others, the services a kommune describes or has a form for, and the laws its own regulations rest on.
import json,glob
from collections import defaultdict
X="../exne/data/";D=json.load(open("data.json"));IX={("law:" if d[1]==0 else "forskrift:" if d[1]==1 else "")+d[4]:i for i,d in enumerate(D["docs"]) if d[1]<2}
codes=[r[0] for r in D["kom"]["rows"]];T=json.load(open(X+"topics.json"))["topics"];KT={c:json.load(open(X+"kommune_topics/%s.json"%c))["figures"] for c in codes}
SH={"nettoinnflytting":"Netto innflytting per 1 000","fodte":"Fødte per 1 000","lavinntekt-barn":"Barn i lavinntektsfamilier","ufore":"Uføretrygdede 18–66 år","enslige-eldre":"80+ som bor alene","lesing":"Lesing 8. trinn, nivå 3–5","regning":"Regning 8. trinn, nivå 3–5","grunnskolepoeng":"Grunnskolepoeng","gruppestorrelse":"Elever per lærer","tilrettelagt":"Elever med tilrettelagt opplæring","fravaer":"Fravær per elev","sfo":"Barn i SFO","skolekroner":"Skole, kr per elev i alderen 6–15","barnehagedekning":"Barn i barnehage","barn-per-ansatt":"Barn per ansatt i barnehage","barnehagelaerere":"Barnehagelærere","barnehagekroner":"Barnehage, kr per barn 1–5 år","hjemmetjeneste":"80+ med hjelp hjemme","sykehjem":"80+ på institusjon","omsorgsbolig":"80+ i døgnbemannet bolig","helsefaglig":"Omsorgsansatte med helsefag","sykehjemsdogn":"Institusjon, kr per døgn","legetimer":"Legetimer per sykehjemsbeboer","leger":"Leger per 10 000","helsestasjon":"Helsestasjon, årsverk per 10 000 unge","hjemmebesok":"Nyfødte med hjemmebesøk","fysioterapi":"Fysioterapeuter per 10 000","undersokelsestid":"Barnevern ferdig innen tre måneder","bekymringsmeldinger":"Barn med bekymringsmelding","barnevernstiltak":"Barn med barnevernstiltak","barn-per-saksbehandler":"Barn per saksbehandler i barnevernet","barnevernkroner":"Barnevern, kr per barn","sosialhjelp":"Sosialhjelp per 1 000","barn-i-sosialhjelp":"Barn i familier med sosialhjelp per 1 000","kommunale-boliger":"Kommunale boliger per 1 000","boligavslag":"Avslag på kommunal bolig","startlan":"Startlån per 1 000","introdeltakere":"Introduksjonsstønad per 1 000","etter-introprogram":"I jobb eller skole etter introprogram","introkroner":"Introordning, tusen kr per mottaker","byggesak-tolv-uker":"Byggesak med tolvukersfrist","byggesak-tre-uker":"Byggesak med treukersfrist","dispensasjoner":"Byggesaker med dispensasjon","planforslag":"Tid for planforslag","byggesaksgebyr":"Gebyr for enebolig","sysselsatte":"I arbeid, 15–74 år","arbeidsplasser":"Arbeidsplasser per 100 i arbeid","privat-sektor":"Jobber i privat sektor","nye-foretak":"Nye foretak per 1 000","veikroner":"Vei, kr per kilometer","veivedlikehold":"Veipenger til vedlikehold","sykkelvei":"Veier for syklende","lekkasje":"Drikkevann som lekker","vannror":"Vannrør fornyet i året","avlopsror":"Avløpsrør fornyet i året","rensekrav":"Bor med rensing under kravet","vanngebyr":"Vanngebyr","avlopsgebyr":"Avløpsgebyr","avfallsgebyr":"Avfallsgebyr","gjenvinning":"Avfall som gjenvinnes","dyrka-jord":"Dyrka jord omdisponert","planer-natur":"Nye planer for natur og klima","byggesak-vern":"Ja til bygging i vernede områder","rekreasjon":"Areal til lek og rekreasjon","bibliotekbesok":"Bibliotekbesøk per innbygger","kulturskole":"Barn i kulturskolen","kulturskoleko":"Barn i kulturskolekø","branntilsyn":"Branntilsyn i risikobygg","bygningsbranner":"Bygningsbranner per 1 000","brannarsverk":"Brannvern, årsverk per 1 000","vedlikehold":"Vedlikehold av bygg, kr per m²","energibruk":"Energibruk per m²","energikroner":"Energi, kr per m²","driftsresultat":"Netto driftsresultat","sparepenger":"Sparepenger","gjeld":"Netto lånegjeld","arsverk":"Årsverk i kommunen per 1 000","administrasjon":"Årsverk i administrasjon","pa-plass":"Ansatte på jobb, uten langt fravær"}
fig=[];val=[];top=[]
for t in T:
    laws=[IX[l["id"]] for l in t["laws"] if l["id"] in IX];top.append([t["label"],laws])
    for f in t["figures"]:
        i=f["id"];money=f["unit"] in("kroner","tusen kroner");a="Demografi" if t["id"]=="befolkning-og-levekar" or i=="sysselsatte" else "Økonomi" if money or t["id"] in("okonomi","arbeidsgiver") else "Tjenester"
        s=SH.get(i) or (t["label"]+", kr per innb.");u={"prosent":"%","kroner":"kr","tusen kroner":"","dager":"dager","kWh":"kWh","dekar":"dekar","timer":"timer"}.get(f["unit"],"")
        fig.append([i,s,f["label"],t["label"],a,u,f["decimals"],f["year"],f["table_number"],f["exact"].startswith("https://data.ssb.no")]);val.append([(KT[c].get(i) or {}).get("value") for c in codes])
assert len({f[1] for f in fig})==len(fig),[f[1] for f in fig if sum(g[1]==f[1] for g in fig)>1]
st={};lab=[];
def num(k,n):
    if k not in st:st[k]=len(lab);lab.append(n)
    return st[k]
page=[];form=[];law=[];U={}
for c in codes:
    try:d=json.load(open(X+"kommune_local/%s.json"%c))
    except FileNotFoundError:d={"service_pages":[],"service_forms":[],"local_regulations":[]}
    P={};F={};L=defaultdict(int)
    for s in d["service_pages"]:
        if s["pages"]:P[num(s["id"],s["label"])]=s["pages"][0]["url"]
    for s in d["service_forms"]:
        q=s.get("service_type")
        if q and s["forms"]:F.setdefault(num(q["id"],q["label"]),s["forms"][0]["url"])
    for r in d["local_regulations"]:
        for k in {b.get("document_id") for b in r["legal_basis"]}:
            if k in IX:L[IX[k]]+=1
    page.append(sorted(P));form.append(sorted(F));law.append(sorted(([k,n] for k,n in L.items()),key=lambda x:-x[1]));U[c]={**F,**P}
fo=json.load(open("lag-folk.json"));C=fo["cuts"];pop=[[sum(fo["k"][c][y][i] for c in fo["k"]) for i in range(len(C))] for y in(0,14)]
H={"kindergarten":["2005-06-17-64"],"school":["2023-06-09-30","2003-07-04-84"],"after_school":["2023-06-09-30"],"upper_secondary":["2023-06-09-30","2003-07-04-84"],"university":["2024-03-08-9"],"child_welfare":["2021-06-18-97"],"hospital":["1999-07-02-61","1999-07-02-63"],"mental_health":["1999-07-02-62","1999-07-02-61"],"home_care":["2011-06-24-30","1999-07-02-63"],"nursing_home":["2011-06-24-30","1999-07-02-63"]}
use={}
for v in fo["s"]:
    if v["id"] not in H:continue
    n=[0,0]
    for a,b,k in v["ages"]:
        I=[i for i,c in enumerate(C) if c>=a and(b is None or c<=b)];p=sum(pop[0][i] for i in I)
        for y in(0,1):n[y]+=k*sum(pop[y][i] for i in I)/p
    for l in H[v["id"]]:
        i=IX["law:"+l]
        if i not in use or use[i][1]<n[0]:use[i]=[v["n"],round(n[0]),round(n[1]),v.get("many")]
ss=json.load(open(X+"section_services.json"))["services"];kf={f["code"]:f for f in json.load(open(X+"kostra_functions.json"))["functions"]};cost={}
for k,v in ss.items():
    F=[kf[c] for c in v["kostra_functions"] if c in kf]
    if F:cost[k.split(":",1)[1]]=[", ".join(f["label"] for f in F),round(sum(f["net_operating_expenditure"] or 0 for f in F)/1e6,2)]
json.dump({"fig":fig,"v":val,"top":top,"st":lab,"stid":[k.split(":",1)[1] for k in st],"page":page,"form":form,"law":law,"use":use,"cost":cost},open("kom.json","w"),ensure_ascii=False,separators=(",",":"));json.dump(U,open("kom-lenker.json","w"),ensure_ascii=False,separators=(",",":"))
import os
print(len(fig),len(lab),"pages",sum(bool(p) for p in page),"forms",sum(bool(p) for p in form),"law",sum(bool(p) for p in law),use,len(cost),list(cost.items())[:3],os.path.getsize("kom.json"),os.path.getsize("kom-lenker.json"))
print([D["docs"][i][0] for i in sorted({k for l in law for k,_ in l},key=lambda k:-sum(n for l in law for q,n in l if q==k))[:20]])
q=json.load(open(X+"ministries.json"))["duty_candidates"];IX2={("law:" if d[1]==0 else "forskrift:")+d[4]:i for i,d in enumerate(D["docs"]) if d[1]<2};k=json.load(open("kom.json"));k["duty"]={IX2[a]:n for a,n in q.items() if a in IX2};json.dump(k,open("kom.json","w"),ensure_ascii=False,separators=(",",":"));print("duties",len(k["duty"]),sum(k["duty"].values()))
# The lines of the state budget behind each group in the picture, by chapter, with Stortinget's own decision for each, and the laws an AI has tied to them.
s=json.load(open(X+"state_budget.json"));RI={"tax_people":"intax_people","social_security":"intax_people","vat":"invat","fees":"invat","employers":"inemployers","tax_companies":"intax_companies","returns":"inreturns","other":"inreturns","fund":"infund"}
RO={"pension":"pension","sick":"sick","families":"families","jobless":"jobless","students":"jobless","power":"power","housing":"power","kommuner":"kommuner","hospitals":"hospitals","care":"care","schools":"schools","state":"state","defence":"defence","roads":"roads","abroad":"abroad","business":"business","farming":"business","associations":"associations","lenders":"associations","others":"associations"}
urls=[];B={}
def ui(u):
    if not u:return -1
    if u not in urls:urls.append(u)
    return urls.index(u)
T2=json.load(open(X+"budget_ties.json"));tie={}
for side,L,f in(("spending",s["spending_lines"],lambda l:"out"+RO[l["receiver"]] if l.get("receiver") in RO else None),("income",s["income_lines"],lambda l:RI.get(l.get("income_group")))):
    for l in L:
        g=f(l)
        if not g:continue
        k=(l["chapter"],l["chapter_title"]);r=B.setdefault(g,{}).setdefault(k,[l["chapter"],l["chapter_title"],0,0,-1,[],(l.get("ministry") or "")]);r[2]+=l["before"] or 0;r[3]+=l["now"] or 0
        if r[4]<0 and l["source"]=="stortinget":r[4]=ui(l["source_url"])
        r[5].append([l["post"],l["post_title"],round((l["before"] or 0)/1e6,1),round((l["now"] or 0)/1e6,1)])
        for t in T2:
            if t["side"]==side and t["budget_chapter"]==l["chapter"].zfill(4) and(not t["posts"] or l["post"] in{p["post"] for p in t["posts"]}):
                i=IX2.get(t["document_id"])
                if i is not None:tie.setdefault(g,{}).setdefault(i,{})[(l["chapter"],l["post"],l["post_title"])]=l["now"] or 0
bud={}
for g,R in B.items():
    L=sorted(R.values(),key=lambda r:-max(r[2],r[3]))
    bud[g]=[[[r[0],r[1],round(r[2]/1e6,1),round(r[3]/1e6,1),r[4],sorted(r[5],key=lambda p:-p[3]),r[6]] for r in L],sorted(([i,round(sum(v.values())/1e6,1)] for i,v in tie.get(g,{}).items()),key=lambda x:-x[1])]
json.dump({"u":urls,"g":bud},open("budsjett.json","w"),ensure_ascii=False,separators=(",",":"));A2=D["money"];print("budget",{g:(len(v[0]),round(sum(r[3] for r in v[0])/1e3,1),len(v[1])) for g,v in bud.items()},os.path.getsize("budsjett.json"))
