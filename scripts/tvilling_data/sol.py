import os
# Solutions as rows: our own prototypes, KS (its service catalogue and its overview of what each kommune has stated), GitHub, forms in Altinn, others.
import json,re,html,collections,openpyxl
W=os.environ["TVILLING_WORK"]+"/ws/";K=W+"../ks/"
w=json.load(open(W+"win.json"));six=json.load(open(W+"six.json"));D=json.load(open(W+"data.json"));ID={t["id"]:i for i,t in enumerate(w["tj"])};IX=lambda *a:[ID[x] for x in a if x in ID]
KN={r[0]:i for i,r in enumerate(D["kom"]["rows"])}
S=[x for x in six["sol"] if x[4]!="ks"];ks=[];sysn=len(w["sys"]) if "nsys" not in w else w["nsys"];w["nsys"]=sysn;w["sys"]=w["sys"][:sysn]
S=[x for x in S if not(x[4]=="sys" and x[5]>=sysn)];S=[x[:8]+[None]*(10-len(x[:8])) for x in S]
hjem=IX("helse-og-omsorgstjenester-i-hjemmet","praktisk-bistand-og-opplaering","hjemmesykepleie");syke=IX("sykehjemsplass","opphold-i-sykehjem","langtidsopphold-i-sykehjem");hjem=hjem or [i for x,i in ID.items() if "hjemme" in x][:1];syke=syke or [i for x,i in ID.items() if "sykehjem" in x][:2]
COL={8:("barnehage",IX("redusert-foreldrebetaling-i-barnehage","barnehageplass")),9:("SFO",IX("redusert-foreldrebetaling-i-sfo")),13:("hjemmetjenester",hjem),14:("hjemmetjenester",hjem),16:("sykehjem",syke),17:("sykehjem",syke),19:("eiendomsskatt",IX("fritak-for-eiendomsskatt","innsyn-i-eiendomsskatt","klage-paa-eiendomsskatt"))}
NM=[(r"visma flyt barnehage","Visma Flyt Barnehage","Visma","https://www.visma.com/"),(r"visma flyt skole","Visma Flyt Skole","Visma","https://www.visma.com/"),(r"^ist","IST Barnehage","IST","https://www.ist.com/no/"),(r"vigilo","Vigilo","Vigilo","https://vigilo.no/"),(r"gerica","Gerica","Tietoevry",None),(r"visma profil","Visma Profil","Visma","https://www.visma.com/"),(r"helseplattformen","Helseplattformen","Helseplattformen",None),(r"cosdoc","CosDoc","DIPS",None),(r"komtek","Norkart Komtek","Norkart",None),(r"^norconsult proaktiv","Norconsult ProAktiv","Norconsult",None),(r"^(ks )?fiks$","Fiks skatte- og inntektsopplysninger","KS Digital",None)]
R=list(openpyxl.load_workbook(K+"o.xlsx",read_only=True).worksheets[0].iter_rows(values_only=True));use=collections.defaultdict(lambda:[set(),collections.OrderedDict(),set()]);missing=set()
for r in R[3:]:
    no=str(r[0] or "").strip().zfill(4)
    if not re.fullmatch(r"\d{4}",no):continue
    if no not in KN:missing.add(no);continue
    for c,(what,sv) in COL.items():
        v=str(r[c] or "").strip().lower() if c<len(r) else ""
        for p,n,o,u in NM:
            if v and re.search(p,v):use[n][0].add(KN[no]);use[n][1][what]=1;use[n][2].update(sv);break
print("not in the kommune list",missing);SRC="https://ksdigital.no/wp-content/uploads/2026/08/Offentlig-Oversikt-over-avtaler-og-pakobling.xlsx"
kind=lambda x:1 if x[4]=="ks" or "KS Digital" in (x[2] or "") and "github.com" not in x[6] else 2 if "github.com" in x[6] else 0 if x[4]=="demo" else 3 if x[4]=="form" else 4
for p,n,o,u in NM:
    if n not in use:continue
    kom,what,sv=use[n];hit=next((x for x in S if x[4]=="sys" and x[0].lower()==n.lower()),None);say=", ".join(what)
    if hit:hit[8]=sorted(kom);hit[9]=say;hit[3]=sorted(set(hit[3])|sv);continue
    w["sys"].append({"title":n,"owner":o,"does":"Fagsystem kommuner har oppgitt for "+say+".","note":"Lest i KS Digitals oversikt over avtaler og påkobling, august 2026.","url":u or SRC,"kind":"commercial","licence":None,"country":None,"checked_on":"2026-12-28"})
    S.append([n,4,o,sorted(sv),"sys",len(w["sys"])-1,u or SRC,None,sorted(kom),say])
for g in({"title":"Altinn Studio","owner":"Digdir","does":"Bygg og kjør digitale skjemaer og tjenester med innlogging, signering og meldinger.","url":"https://github.com/Altinn/altinn-studio"},{"title":"Fiks arkiv, spesifikasjon","owner":"KS Digital","does":"Arkiverer saken i kommunens sak- og arkivsystem uansett leverandør.","url":"https://github.com/ks-no/fiks-arkiv-specification"}):
    w["sys"].append({**g,"note":None,"kind":"open_source","licence":"MIT","country":None,"checked_on":"2026-12-22"});S.append([g["title"],2,g["owner"],[],"sys",len(w["sys"])-1,g["url"],None,None,"Kan brukes i mange tjenester"])
TIE={"fiks-digisos":IX(*[t["id"] for t in w["tj"] if any(w["sys"][j]["title"].startswith("Fiks Digisos") for j in t["sys"])]),"fiks-konsesjon":IX("egenerklaering-om-konsesjonsfrihet","konsesjon-og-boplikt"),"ks-bekymringsmelding":IX("bekymringsmelding-og-undersoekelse-i-barnevernet"),"ks-bibliotek":IX("folkebibliotek"),"felles-formidlingslosning":IX("folkebibliotek"),"ks-digitalt-ledsagerbevis":IX("ledsagerbevis"),"ks-hjelpemiddel":IX("korttidsutlaan-av-hjelpemidler"),"min-kommune-barnevern":IX("barnevernstiltak","hjelpetiltak-fra-barnevernet"),"chat-barnevern":IX("hjelpetiltak-fra-barnevernet"),"fiks-smittevern":IX("vaksinasjon-og-smittevern"),"tilskuddsforvaltning-2":IX("generelle-tilskuddsordninger","andre-lokale-tilskudd")}
w["ks"]=[]
for u,_,t,d,_2 in json.load(open(K+"ks.json")):
    slug=u.rstrip("/").split("/")[-1];t=re.sub(r"\s*[-–] (KS Digital|prosjektet)$","",t).strip();d=(d or "").strip()
    for _ in range(2):d=re.sub(r"^"+re.escape(t)+r"\s+","",d)
    if d.endswith("…") or not re.search(r"[.!?]$",d):
        m=re.match(r"(.*[.!?])\s",d);d=m[1] if m else d.rstrip("…").strip()+" …"
    d=t+" "+d if re.match(r"(er|gir|gjør|letter|deler|skal) ",d) else d
    dev="utvikling" in u or "utviklingsprosjekter" in u;w["ks"].append({"t":t,"d":d,"u":u,"dev":dev});S.append([t,1,"KS Digital",TIE.get(slug,[]),"ks",len(w["ks"])-1,u,None,None,"Under utvikling" if dev else None])
for x in S:x[1]=kind(x)
S.sort(key=lambda x:(x[1],x[0].lower()));six["sol"]=S;six["hours"]=json.load(open(W+"../simk/hours.json"))
six["cat"]=[["KS Digitals tjenester","https://ksdigital.no/tjenestene/"],["KS på GitHub","https://github.com/ks-no"],["Felles datakatalog","https://data.norge.no/"],["Oversikt over hva kommunene bruker (KS)",SRC]]
for i,t in enumerate(w["tj"]):t["sys"]=[x[5] for x in S if x[4]=="sys" and i in x[3]];t["ks"]=[x[5] for x in S if x[4]=="ks" and i in x[3]]
for f,o in(("win.json",w),("six.json",six)):json.dump(o,open(W+f,"w"),ensure_ascii=False,separators=(",",":"))
print(len(S),collections.Counter(x[1] for x in S));[print(x[0],len(x[8] or []),x[9],[w["tj"][i]["id"] for i in x[3]]) for x in S if x[8]];[print("KS",k["t"],"|",k["d"][:150]) for k in w["ks"]]
