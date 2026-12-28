# Who does what on each service: read from what the build already holds, and who supervises from the words of the laws themselves.
import json,glob,os,re,collections
E=os.environ["TVILLING_WORK"]+"/exne/data/";W=os.environ["TVILLING_WORK"]+"/ws/";J=lambda p:json.load(open(p));C=collections.Counter
key=lambda i:("l" if i.startswith("law:") else "f")+i.split(":")[1];tail=lambda i:i.split(":",2)[2] if i and i.count(":")>1 else None
def ref(q):
    s=q.get("source") if isinstance(q.get("source"),dict) else {}
    return [key(q["document_id"]) if q.get("document_id") else None,q.get("section_number"),q.get("section_title"),tail(q.get("section_id")),(q.get("document_short_title") or q.get("document_title") or ": ".join(x for x in(s.get("publisher"),s.get("title")) if x) or "Kilden").split(" – ")[0],q.get("url") or s.get("url"),q.get("quote")]
B=[("Statsforvalteren",r"statsforvaltar?e?n\b|statsforvalteren|fylkesmannen"),("Statens helsetilsyn",r"statens helsetilsyn"),("Mattilsynet",r"mattilsynet"),("Arbeidstilsynet",r"arbeidstilsynet"),("Finanstilsynet",r"finanstilsynet"),("Datatilsynet",r"datatilsynet"),("Forbrukertilsynet",r"forbrukertilsynet"),("Konkurransetilsynet",r"konkurransetilsynet"),("Utdanningsdirektoratet",r"utdanningsdirektoratet"),("Helsedirektoratet",r"helsedirektoratet"),("Miljødirektoratet",r"miljødirektoratet"),("Fiskeridirektoratet",r"fiskeridirektoratet"),("Landbruksdirektoratet",r"landbruksdirektoratet"),("Arbeids- og velferdsdirektoratet",r"arbeids- og velferds(?:direktoratet|etaten)"),("Direktoratet for samfunnssikkerhet og beredskap",r"direktoratet for samfunns(?:sikkerhet|tryggleik) og beredskap"),("Direktoratet for byggkvalitet",r"direktoratet for byggkvalitet"),("Direktoratet for medisinske produkter",r"direktoratet for medisinske produkt\w*|statens legemiddelverk"),("Direktoratet for strålevern og atomsikkerhet",r"direktoratet for strålevern og atom\w+|statens strålevern"),("Direktoratet for høyere utdanning og kompetanse",r"direktoratet for høyere utdanning og kompetanse"),("NOKUT",r"\bnokut\b|nasjonalt organ for kvalitet i utdanningen"),("Reguleringsmyndigheten for energi",r"reguleringsmyndigheten for energi"),("Norges vassdrags- og energidirektorat",r"norges vassdrags- og energidirektorat|\bnve\b"),("Havindustritilsynet",r"havindustritilsynet|petroleumstilsynet"),("Sokkeldirektoratet",r"sokkeldirektoratet|oljedirektoratet"),("Statens vegvesen",r"statens vegvesen|vegdirektoratet"),("Statens jernbanetilsyn",r"statens jernbanetilsyn"),("Luftfartstilsynet",r"luftfartstilsynet"),("Sjøfartsdirektoratet",r"sjøfartsdirektoratet"),("Kystverket",r"kystverket"),("Nasjonal kommunikasjonsmyndighet",r"nasjonal kommunikasjonsmyndi\w+"),("Medietilsynet",r"medietilsynet"),("Lotteri- og stiftelsestilsynet",r"lotteri- og stiftelsestilsynet|lotteritilsynet|stiftelsestilsynet"),("Skatteetaten",r"skattekontoret|skatteetaten|skattedirektoratet"),("Tolletaten",r"tolletaten|tollmyndighetene|tolldirektoratet"),("Politiet",r"\bpolitiet\b|politidirektoratet"),("Kartverket",r"kartverket"),("Riksantikvaren",r"riksantikvaren"),("Nasjonalarkivet",r"nasjonalarkivet|riksarkivaren|arkivverket"),("Husbanken",r"husbanken"),("Digitaliseringsdirektoratet",r"digitaliseringsdirektoratet"),("Domstoladministrasjonen",r"domstoladministrasjonen"),("Advokattilsynet",r"advokattilsynet|tilsynsrådet for advokatvirksomhet"),("Diskriminerings- og likestillingsombudet",r"likestillings- og diskrimineringsombudet"),("Fylkeskommunen",r"fylkeskommunen\b"),("Kommunen",r"\bkommunen\b|\bkommunene\b"),("Departementet",r"\bdepartementet\b"),("Kongen",r"\bkongen\b")]
V=re.compile(r"\b(?:skal |kan |skal også |)(?:føre|fører|førar|utøve|utøver|har|ha) (?:\w+ ){0,4}?tilsyn(?:et)?\b(?! av | hos lege)|\ber (?:\w+ ){0,3}?(?:tilsynsmyndighet|tilsynsorgan|tilsynsmyndigheit)\b|\btilsyn(?:et)? .{0,90}? (?:føres|førast|utøves|utføres) av\b",re.I)
SKIP=re.compile(r"kommunen skal føre tilsyn|foresatte|foreldre|legetilsyn",re.I);sup={}
for p in glob.glob(E+"doc/*.json"):
    d=J(p);k=key(d["document"]["id"]);L=[]
    for s in d["sections"]:
        if s["status"]!="in_force" or "ilsyn" not in (s["text"] or ""):continue
        for q in re.split(r"(?<=[.!?])\s+(?=[A-ZÆØÅ(])|\n",s["text"]):
            m=V.search(q)
            if not m or len(q)>900:continue
            if re.search(r"\bav$",m[0]):
                near=q[m.end():m.end()+110];H=sorted((x.start(),x.end(),n) for n,r in B for x in re.finditer(r,near,re.I));H=H[:1]+[h for i,h in enumerate(H[1:]) if re.fullmatch(r"\s*(?:,|og|eller|samt)\s*",near[H[i][1]:h[0]])] if H and H[0][0]<6 else []
            else:
                near=q[max(0,m.start()-190):m.start()];H=sorted((x.start(),x.end(),n) for n,r in B for x in re.finditer(r,near,re.I))
                if H:
                    gap=near[H[-1][1]:]
                    if len(gap)>75 or re.search(r"for å|hvem|kven|personan|personer|utpe|oppn|peik|treng|krev|gi |bestem|fastset|\bom\b|\bnår\b|\bsom\b(?! uavhengig)|departementet",gap,re.I):H=[]
                    else:
                        K=[H[-1]]
                        for h in reversed(H[:-1]):
                            if re.fullmatch(r"\s*(?:,|og|eller|samt|og/eller)\s*",near[h[1]:K[0][0]]):K.insert(0,h)
                            else:break
                        H=K
            N=list(dict.fromkeys(h[2] for h in H))
            if not N or N==["Kongen"]:continue
            OB=bool(re.search(r"kommunen(?:e)?s |kommunan?es |kommunal|fylkeskommunen",q[m.end():],re.I));L.append([N,s["number"],tail(s["id"]),q.strip()[:420],OB])
    if L:sup[k]=L[:14]
print("documents with a supervisor",len(sup),C(n for L in sup.values() for x in L for n in x[0]).most_common(16))
w=J(W+"win.json");D=J(W+"data.json");DM={}
for p in glob.glob(E+"doc/*.json"):
    d=J(p)["document"];DM[key(d["id"])]=[(d["short_title"] or d["title"]).split(" – ")[0],d["ministries"]]
def appeal(t):
    x=t.strip().rstrip(".");l=x.lower();dele="gitt oppgaven videre" in l
    if "utdanningsdirektoratet. i noen saker" in l:return["Utdanningsdirektoratet"],1
    if l.startswith("et overordnet organ, eller det organet arbeids-"):return["Organ i Nav"],0
    if "nasjonalt klageorgan for helsetjenesten" in l:return["Nasjonalt klageorgan for helsetjenesten"],0
    if l.startswith("kommunestyret eller fylkestinget"):return["Klagenemnd i kommunen eller fylket"],0
    if l.startswith(("kommunestyret","en klagenemnd som kommunestyret","kommunens klageorgan")):return["Kommunens egen klagenemnd"],0
    if l.startswith("fylkestinget"):return["Klagenemnd i fylket"],0
    if l.startswith("statsforvalteren") or "som statsforvalteren har oppnevnt" in l:return["Statsforvalteren"],int(dele)
    if l.startswith("lånekassens"):return["Lånekassens klagenemnd"],0
    if l.startswith("barneverns-"):return["Barneverns- og helsenemnda"],0
    if l.startswith("riksvalgstyret"):return["Riksvalgstyret"],0
    if l.startswith("kommunen"):return["Kommunen selv"],0
    if l.startswith(("kystverket","datatilsynet")):return[x.split(".")[0].split(",")[0]],0
    return["Et annet organ"],int(dele)
A=J(E+"service_appeals.json");T={t["id"].split(":")[1]:t for t in J(E+"service_types.json")};un=C()
for t in w["tj"]:
    o=T[t["id"]];docs=list(dict.fromkeys(x[0] for x in t["law"] if x[0]));a=collections.OrderedDict()
    for k in docs:
        for m in DM.get(k,[None,[]])[1]:a.setdefault(m,[]).append(k)
    lv=o["level"];u=[t["st"][0]] if t["st"] else (["Kommunen"] if lv=="kommune" else ["Fylkeskommunen"] if lv=="fylkeskommune" else ["Kommunen","Fylkeskommunen"])
    kl=[];kn=[];no=0
    for r in (A.get(o["id"]) or {}).get("rules",[]):
        if r["no_appeal"]:no=1
        x=r["body"] or {}
        if x.get("text"):
            n,dl=appeal(x["text"]);kl.append([n,dl,x["text"],[ref(q) for q in x["passages"]],x["state"]]) if x["text"] not in [z[2] for z in kl] else [z[3].extend(e for e in [ref(q) for q in x["passages"]] if e[:4] not in [g[:4] for g in z[3]]) for z in kl if z[2]==x["text"]];kn+=[z for z in n if z not in kn]
    ti=[];tn=[]
    for k in docs:
        for N,no2,tl,q,ob in sup.get(k,[]):
            if ob and lv=="stat":continue
            M=[DM[k][1][0] if n=="Departementet" and DM[k][1] else n for n in N];ti.append([M,k,no2,tl,DM[k][0],q]);tn+=[z for z in M if z not in tn and not(z=="Kommunen" and lv!="stat")]
    t["ro"]={"a":[[m,ks] for m,ks in a.items()],"u":u,"o":t["st"][1] if t["st"] else None,"os":((o.get("state") or {}).get("ministry_source") or {}).get("url"),"k":kl,"kn":kn,"no":no,"t":ti[:10],"tn":tn[:4]}
    un["k"]+=bool(kn);un["t"]+=bool(tn);un["a"]+=bool(a)
w["sup"]={k:v[:6] for k,v in sup.items()};S2=[(k,x[1],x[0],x[3][:170]) for k,v in list(sup.items())[::14] for x in v[:1]];[print("  ",z) for z in S2]
print(un,"of",len(w["tj"]),C(z for t in w["tj"] for z in t["ro"]["tn"]).most_common(20));print(C(z for t in w["tj"] for z in t["ro"]["kn"]))
for t in w["tj"][::55]:print(t["id"],[m[0] for m in t["ro"]["a"]],t["ro"]["u"],t["ro"]["kn"],[(x[0],x[4],x[2],x[5][:110]) for x in t["ro"]["t"]][:2])
six=J(W+"six.json");six["ro"]=[[[m[0] for m in t["ro"]["a"]],t["ro"]["u"],t["ro"]["kn"] or (["Kan ikke klages på"] if t["ro"]["no"] else []),t["ro"]["tn"],int(any(k[1] for k in t["ro"]["k"]))] for t in w["tj"]]
for f,o in(("win.json",w),("six.json",six)):json.dump(o,open(W+f,"w"),ensure_ascii=False,separators=(",",":"))
