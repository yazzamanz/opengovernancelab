# Who and where: every public body with the part it has in each rule and service, who a service is for, how many EU acts a rule refers to, and which kommuner SSB calls alike.
import json,re
from collections import Counter,defaultdict
X="../exne/data/";J=lambda p:json.load(open(p));D=J("data.json");w=J("win.json");docs=D["docs"];IX={("law:" if d[1]==0 else "forskrift:" if d[1]==1 else "")+d[4]:i for i,d in enumerate(docs)}
SAME={"organ i nav":"Nav","arbeids- og velferdsetaten":"Nav","arbeids- og velferdsdirektoratet":"Nav","nav arbeids- og velferdsetaten":"Nav","bufdir":"Bufdir","bufdir (barne-, ungdoms- og familiedirektoratet)":"Bufdir","barne-, ungdoms, og familiedirektoratet":"Bufdir","barne-, ungdoms- og familiedirektoratet":"Bufdir","lånekassens klagenemnd":"Lånekassens klagenemnd","kommunen selv":"Kommunen","kommunens egen klagenemnd":"Klagenemnd i kommunen","klagenemnd i kommunen eller fylket":"Klagenemnd i kommunen","klagenemnd i fylket":"Klagenemnd i fylkeskommunen","kommunal- og moderniseringsdepartementet":"Kommunal- og distriktsdepartementet","miljøverndepartementet":"Klima- og miljødepartementet","direktoratet for samfunnssikkerhet og beredskap (dsb)":"Direktoratet for samfunnssikkerhet og beredskap","norges vassdrags- og energidirektorat (nve)":"Norges vassdrags- og energidirektorat","registerenheten i brønnøysund":"Brønnøysundregistrene","statens kartverk":"Kartverket","nasjonal sikkerhetsmyndighet (nsm)":"Nasjonal sikkerhetsmyndighet","helsenorge (helsedirektoratet og norsk helsenett)":"Helsedirektoratet","statens lånekasse for utdanning":"Lånekassen","de nasjonale forskningsetiske komiteene (fek)":"De nasjonale forskningsetiske komiteene","nibio - norsk institutt for bioøkonomi":"NIBIO","helfo":"Helfo","økokrim":"Økokrim","nokut":"NOKUT"}
# Left out: not a public body with a task under the rules, or a single kommune that wrote a guide.
OUT=re.compile(r" kommune$|norce|røde kors|bymisjon|\bdnb\b|\bks\b|^et annet|debio|hjelpefond|^fond |reisegaranti|pensjonskasse$|garantikassen|universitet|høgskole|høgskule|\bntnu\b|kunnskapssenter|^departementet$|^kongen$",re.I)
KEEP={"statens pensjonskasse"};names={};cap=lambda s:s[:1].upper()+s[1:]
def one(n):
    n=n.strip();l=n.lower()
    if l in SAME:return SAME[l]
    if OUT.search(n) and l not in KEEP:return None
    if n.isupper():
        n=cap(l)
        for a in("norges","finans","stål"):n=n.replace(" "+a+"tilsyn"," "+a+"tilsyn")
        n=re.sub(r"\b(sf|as)$",lambda m:m[0].upper(),n).replace(" for svalbard"," for Svalbard")
    return names.setdefault(l,n)
def many(s):
    s=re.sub(r"Barne-, ungdoms(?:,|-) og familiedirektoratet","Bufdir",s)
    return [one(x) for x in re.split(r", (?=[A-ZÆØÅ])| og (?=Bufdir)",s)]
FULL=lambda n:n if n.endswith(("departementet","kontor","Stortinget")) else n+"departementet"
R="auktvs"  # responsible ministry, does it, decides complaints, supervises, guides, owns the form
org={};doc=defaultdict(dict);svc=[dict() for _ in D["services"]]
def put(o,i,r,k):
    if not o:return
    q=org.setdefault(o,len(org));o2=(doc[i] if k=="d" else svc[i]);o2[q]="".join(sorted(set(o2.get(q,"")+r),key=R.index))
L=J(X+"documents.json")
for m in L:
    if m[0] in IX:
        for q in m[12] or []:put(one(q),IX[m[0]],"a","d")
P=J(X+"pyramid.json");un=Counter()
for n in P["nodes"]:
    if n["t"]=="guidance":
        for o in many(n["issuer"]):put(o,IX[n["id"]],"v","d")
    elif n["t"]!="service" or docs[IX.get(n["id"],0)][1]==4:pass
F={f["id"]:f["owner_name"] for f in J(X+"forms.json")}
for i,d in enumerate(docs):
    if d[1]==4 and d[4] in F:put(one(F[d[4]]),i,"s","d")
for k,v in w["sup"].items():
    i=IX.get(("law:" if k[0]=="l" else "forskrift:")+k[1:])
    if i is None:continue
    for x in v:
        for n in x[0]:put(one(FULL(D["dep"][docs[i][2]])) if n=="Departementet" and docs[i][2]>=0 else one(n),i,"t","d")
assert len(w["tj"])==len(svc)
for i,t in enumerate(w["tj"]):
    assert t["id"].split(":")[-1]==D["services"][i][4],(t["id"],D["services"][i][4])
    for m,_ in t["ro"]["a"]:put(one(m),i,"a","s")
    for r,k in(("u","u"),("k","kn"),("t","tn")):
        for n in t["ro"][k]:put(one(n),i,r,"s")
GR=lambda n:1 if n.endswith("departementet") or n=="Statsministerens kontor" else 2 if re.match(r"Kommunen|Fylkeskommunen|Klagenemnd i",n) else 0
# Who a service is for, from its own line "Hvem er den for", by the words in it. A service may be for several groups, and one that names none is left without.
AUD=[("Barn og unge",r"\bbarn|\bunge|ungdom|\belev|foster|nyfødt|barnehage"),("Familier",r"famili|foreldre|forsørger|ektepar|foresatte|forelder|gravid|fødsel|omsorg for barn|\bmor\b|\bfar\b|adop"),("Studenter og lærlinger",r"student|studer|lærling|høyere utdanning|vitnemål"),("Eldre",r"\beldre|pensjonist|alderspensj|demens|over 6\d år|over 7\d|hjemmeboende"),("Syke og folk med funksjonsnedsettelse",r"\bsyk|pasient|funksjons|skade|diagnose|uføre|psykisk|rus|helse|pårørende|bistand|rehabilit|koordinert|personlig assistanse|hørsel|synshem|syns"),("Arbeidstakere og arbeidssøkere",r"arbeidstak|arbeidssøk|\bansatt|jobb|arbeidsled|yrkes"),("Bedrifter og næringsdrivende",r"bedrift|næring|virksomhet|foretak|arbeidsgiver|butikk|serverings|bønder|\bbonde|gårdbruk|landbruk|fisker|\beiere? av .*(?:skip|fartøy)|selskap|aktør|entrepren|utbygg|produsent|drosje"),("Boligeiere og byggherrer",r"bolig|\bhus\b|eiendom|tiltakshav|bygg|grunneier|nabo|hytte|tomt|leietak|leier"),("Innvandrere og flyktninger",r"innvandr|flyktning|asyl|utlen|oppholds|statsborgerskap|introduksjonsprogram|norskopplæring"),("Lag og foreninger",r"\blag\b|forening|frivillig|organisasjon|arrangør|kunstner|kultur|idrett"),("Økonomisk vanskeligstilte",r"lav inntekt|gjeld|økonomisk|sosialhjelp|vanskelig(?:e|stil)|uten bolig|råd til"),("Alle innbyggere",r"^alle\b|husholdning|innbygger|publikum"),("Etterlatte",r"etterlat|arving|dødsfall|avdød|død")]
aud=[]
for s in D["services"]:aud.append([k for k,(n,p) in enumerate(AUD) if re.search(p,s[6] or "",re.I)])
E=J(X+"eu_acts.json");LL=[x[0] for x in L];eu=Counter()
for c,v in E.items():
    if isinstance(v,list):
        for i in {x[0] for x in v if isinstance(x,list)}:eu[IX[LL[i]]]+=1
kk=J("../std/kk.json");kn={x["code"]:x["notes"].strip() for x in J("../std/k20.json")["classificationItems"]};G={m["targetCode"]:int(m["sourceCode"][3:]) for m in kk["correspondenceMaps"]};assert all(r[0] in G for r in D["kom"]["rows"])
O=sorted(org,key=lambda o:org[o]);cnt=Counter(o for m in list(doc.values())+svc for o in m)
json.dump({"o":[[o,GR(o),cnt[org[o]]] for o in O],"d":{i:[[a,b] for a,b in m.items()] for i,m in doc.items()},"s":[[[a,b] for a,b in m.items()] for m in svc],"al":{F2.lower():org[one(F2)] for F2 in set(F.values()) if one(F2) in org},"an":[a[0] for a in AUD],"a":aud,"eu":eu,"kg":G,"kn":{int(k[3:]):v for k,v in kn.items()}},open("org.json","w"),ensure_ascii=False,separators=(",",":"))
print(len(O),[(o,cnt[org[o]]) for o in sorted(O,key=lambda o:-cnt[org[o]])]);print("docs",len(doc),"svc",sum(bool(m) for m in svc),"aud",sum(bool(a) for a in aud),Counter(AUD[k][0] for a in aud for k in a));print("no text",sum(not s[6] for s in D["services"]));print("eu",len(eu),[(docs[i][0],n) for i,n in eu.most_common(6)]);import os;print(os.path.getsize("org.json"))
import random;random.seed(4)
for i in random.sample(range(722),22):print([AUD[k][0] for k in aud[i]],"<-",D["services"][i][6])
print([D["services"][i][6] for i in range(722) if not aud[i]][:60])
# Where a form's own link goes: the register's address may be only an office's front page, or a page that is gone.
from urllib.parse import urlparse
LS={r["url"]:r for r in J(X+"link_status.json")};path=lambda u:urlparse(u or "").path.strip("/").lower();wl={};SK="https://www.skatteetaten.no/bedrift-og-organisasjon/skatt/skattemelding-naringsdrivende/"
for u in {f["web_address"] for f in J(X+"forms.json") if f["web_address"]}:
    r=LS.get(u) or {}
    if not path(u) or r.get("verdict")=="moved_home" or path(r.get("final_url") or u) in("person","no","en","nb","forside"):wl[u]="h"
    elif r.get("verdict")=="dead":wl[u]="d"
o=json.load(open("org.json"));o["wl"]=wl;o["wo"]={"RF-1545":SK+"enk/","RF-1546":SK+"selskap/","RF-1547":SK+"innhold-og-struktur-i-skattemeldingen/","RF-1548":SK+"selskap/selskap-med-deltakerfastsetting-sdf/"}
json.dump(o,open("org.json","w"),ensure_ascii=False,separators=(",",":"));print("links",Counter(wl.get(f["web_address"],"ok" if f["web_address"] else "none") for f in J(X+"forms.json")),Counter(r["http_status"] for r in LS.values() if r["verdict"]=="dead"))
