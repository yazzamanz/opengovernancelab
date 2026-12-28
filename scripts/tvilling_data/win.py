# The data of the large window: law texts, forms, services, solutions, errors, bills, local regulations. Loaded when a window is opened.
import json,glob,os,re,collections
S=os.environ["TVILLING_WORK"]+"/";E=S+"exne/data/";W=S+"ws/"
def J(f):
    d=json.load(open(E+f));return d["data"] if isinstance(d,dict) and "data" in d else d
def lst(f):
    d=J(f);return d if isinstance(d,list) else next(v for v in d.values() if isinstance(v,list))
def put(n,o):
    s=json.dumps(o,ensure_ascii=False,separators=(",",":"));open(W+n,"w").write(s);return len(s.encode())
for f in glob.glob(W+"t-*.json")+glob.glob(W+"skj-*.json")+glob.glob(W+"lok-*.json"):os.remove(f)
key=lambda i:("l" if i.startswith("law:") else "f")+i.split(":")[1]           # law:1997-06-13-55 -> l1997-06-13-55
tail=lambda i:i.split(":",2)[2] if i and i.count(":")>1 else None                # the section's own id inside its document
sec=lambda b:[key(b["document_id"]) if b.get("document_id") else None,b.get("section_number"),b.get("section_title"),tail(b.get("section_id")),b.get("document_short_title") or b.get("document_title") or b.get("title") or ((b["source"].get("publisher") or "")+": "+(b["source"].get("title") or "") if isinstance(b.get("source"),dict) else None),b.get("url") or (b["source"].get("url") if isinstance(b.get("source"),dict) else None)] if not b.get("document_id") else [key(b["document_id"]),b.get("section_number"),b.get("section_title"),tail(b.get("section_id")),b.get("document_short_title") or b.get("document_title"),None]
# --- laws and regulations
words=J("coming_words.json");cc=J("coming_changes.json")["rows"];come=collections.defaultdict(list)
for r in cc:
    for p in r["parts"]:come[key(r["document_id"])].append([r["date"],p["change"],p["part"],p["note"],[[w["says"],w["words"]] for w in words.get(p["id"],[])],r["act_id"] and r["act_id"].replace(":","/"),r["act_title"]])
docs=[];titles={}
for p in glob.glob(E+"doc/*.json"):
    d=json.load(open(p));m=d["document"];titles[m["id"]]=m["short_title"] or m["title"]
    ch={};cl=[]
    for c in d["chapters"]:ch[c[0]]=len(cl);cl.append([c[2] if not str(c[2]).startswith("kapittel") else None,c[3]])
    idx={};ss=[]
    for s in d["sections"]:
        idx[s["id"]]=len(ss);n=(d["section_changes"].get(s["id"]) or {}).get("notes") or []
        t=s["title"];t=None if t and re.fullmatch(r"§ ?"+re.escape(str(s["number"])),t) else t
        ss.append([s["number"],t,s["text"],tail(s["id"]),ch.get(s["chapter_id"]),0 if s["status"]=="in_force" else 1,n,s["pictures"] or 0])
    acts={}
    for k,v in d["section_changes"].items():
        for r in v["rows"]:
            if not r["act_href"] or r["role"]=="commencement":continue
            a=acts.setdefault(r["act_href"],[r["act_date"],r["act_href"],r["act_short_title"] or r["act_title"],[]])
            if k in idx and idx[k] not in a[3]:a[3].append(idx[k])
    for r in d["last_change"]:
        a=acts.setdefault(r["act_href"],[r["act_href"].split("/")[1][:10],r["act_href"],None,[]]);a.append(r["in_force"]) if len(a)==4 else None
    og={}
    for k,o in d["origins"].items():
        h=k.replace(":","/");og[h]=[o["title"],[[n["part"],n["text"]] for n in o["named"]],o["law_decision_url"],o["proposed_by"],o["handling"]]
        if h in acts and not acts[h][2]:acts[h][2]=o["title"]
    pw={}
    if "preparatory_works" in (d["legal_sources"] or []):
        for a in json.load(open(E+"legal_sources/%s.json"%os.path.basename(p)[:-5]))["preparatory_works"]["acts"]:pw.setdefault(a["act_id"].replace(":","/"),[]).append([a["recommendation"],a["url"]])
    refs=collections.OrderedDict()
    for r in d["referred_by"]:
        if r[1]!=m["id"]:refs.setdefault(r[1],[r[0],set()]);x=(r[4] if len(r)>4 else None);x in idx and refs[r[1]][1].add(idx[x])
    docs.append([key(m["id"]),{"t":m["title"],"n":m["short_title"],"d":m["dokid"],"f":m["date_in_force_raw"],"st":m["in_force_state"],"rp":m["will_be_repealed_by"],"m":m["ministries"],"c":cl,"s":ss,"h":sorted(acts.values(),key=lambda a:a[0] or "",reverse=True),"o":og,"p":pw,"k":sorted(come.get(key(m["id"]),[]),key=lambda x:x[0] or "9"),"r":[[key(k),v[0],sorted(v[1])] for k,v in refs.items() if ":" in k]}])
sz=[(len(json.dumps(d[1],ensure_ascii=False).encode()),d) for d in docs];sz.sort(key=lambda x:-x[0])
N=60;bins=[[0,{}] for _ in range(N)]
for n,(k,d) in sz:
    b=min(bins,key=lambda b:b[0]);b[0]+=n;b[1][k]=d
shard={k:i for i,b in enumerate(bins) for k in b[1]};tot=[put("t-%d.json"%i,b[1]) for i,b in enumerate(bins)];print("law files",N,sum(tot)//10**6,"MB, largest",max(tot)//1000,"KB")
# --- forms: the register's own facts, the sections they rest on, and the drawn form where its owner has published it
pv={};prev=[]
FK=["heading","text","notice","short","long","date","time","address","file","person","organisation","map","other","one","many","list","group","repeated"]
def fld(f):return [FK.index(f["kind"]),f.get("label"),f.get("help"),(1 if f.get("required") else 0)+(2 if f.get("sometimes") else 0),f.get("options"),[fld(x) for x in f["fields"]] if f.get("fields") else None]
for p in sorted(glob.glob(E+"form_preview/*.json")):
    d=json.load(open(p));prev.append({"t":d["title"],"u":d["web_address"],"j":d["definition_address"],"on":d["retrieved_at"][:10],"n":d["field_count"],"p":[[g["title"],1 if g.get("sometimes") else 0,[fld(f) for f in g["fields"]]] for g in d["pages"]]})
    for f in d["forms"]+d["services"]:pv.setdefault(f,len(prev)-1)
B=18;pz=[put("skj-%d.json"%i,prev[i*B:(i+1)*B]) for i in range((len(prev)+B-1)//B)];print("forms drawn",len(prev),[x//1000 for x in pz])
fl=collections.defaultdict(list)
for l in lst("form_links.json"):
    if l["to_document_id"]:fl[l["form_id"]].append([key(l["to_document_id"]),l["section_number"],None,tail(l["to_id"]) if l["to_kind"]=="section" else None,l["to_document_short_title"] or l["to_document_title"],None])
F=lst("forms.json");forms=[{"id":f["id"].split(":")[-1],"no":f["number"],"ask":f["asks_for"],"askw":f["asks_for_as_written"],"att":f["attachments"],"attw":f["attachments_as_written"],"who":f["audience_note"],"org":f["organisation_forms"],"ind":[i if isinstance(i,str) else i.get("name") or i.get("label") or str(i) for i in f["industries"]],"lang":f["languages"],"mp":f["minutes_paper"],"occ":[[o["kind"],o["application"] or o["event"],o["note"],o["gives"],o["times_per_year"],[d if isinstance(d,str) else d.get("text") or d.get("name") or "" for d in o["deadlines"]]] for o in f["occasions"]],"re":f["reuses"],"units":f["units_stated"],"pur":f["purposes"],"law":fl[f["id"]],"pv":pv.get(f["id"]),"api":f["source_uri"]} for f in F]
# --- services
A=J("service_appeals.json");bb=J("build_basis.json");demo={d["service_type_id"]:d for d in lst("service_prototypes.json")};T=lst("service_types.json")
def ans(x):return x and [x["text"],[[*sec(p),p["quote"]] for p in x["passages"]],x["state"]]
tj=[]
for t in T:
    a=A.get(t["id"]) or {};sl=t["id"].split(":")[1];pg=E+"service_pages/%s.json"%sl
    de=t["description"] or {}
    tj.append({"id":sl,"res":t.get("result") or (t.get("purpose") if isinstance(t.get("purpose"),str) else None),"st":[t["state"]["body"],t["state"]["ministry"]] if t.get("state") else None,"txt":[[p["text"],[sec(s) for s in p["sections"]],(p["source"] or {}).get("url") if isinstance(p["source"],dict) else None] for p in de.get("passages",[])],
     "law":[[*sec(b),b["role"],b.get("fit_note")] for b in t["legal_basis"]],"app":[[ans(r["body"]),ans(r["deadline"]),ans(r["send_to"]),r["no_appeal"] and (r["no_appeal"].get("text") if isinstance(r["no_appeal"],dict) else str(r["no_appeal"]))] for r in a.get("rules",[]) if any((r[k] or {}).get("text") for k in("body","deadline","send_to"))],
     "pg":[[x["kommune"],x["title"],x["url"]] for x in json.load(open(pg))] if os.path.exists(pg) else [],"src":[[s["title"],s["url"]] for s in t.get("sources") or [] if s.get("url")],"kom":t["kommuner_with_a_form"],
     "reg":[[r["title"],r["authority_name"],r["catalogue_page"],pv.get(r["id"])] for r in t["registered_services"] or []],"sys":[i for i,s in enumerate(bb["solutions"]) if t["id"] in s["service_types"]],"demo":demo[t["id"]]["path"].split("/")[1] if t["id"] in demo else None,"by":t["drafted"]})
SY=[{k:s[k] for k in("title","owner","does","note","url","kind","licence","country","checked_on")} for s in bb["solutions"]]
DM={d["path"].split("/")[1]:{"t":d["title_nb"],"s":d["service_type_label"],"g":d["gaps_nb"],"q":d["open_nb"],"n":d["now"],"on":d["written_on"]} for d in demo.values()}
for s in DM:   # one page with its scripts inside, to be shown in a frame
    q="/home/user/opengovernancelab/site/portal/demo/%s/"%s;h=open(q+"index.html").read()
    h=re.sub(r'<script src="([^"]+)"></script>',lambda m:"<script>"+open(q+m[1]).read().replace("</script","<\\/script")+"</script>",h)
    h=h.replace('href="tests.json"','href="https://forvaltningstvilling.no/demo/%s/tests.json" target="_blank"'%s).replace('href="../../','target="_blank" href="https://forvaltningstvilling.no/')
    put("demo-%s.json"%s,{"h":h})
# --- errors
R=[x for x in lst("rule_faults.json") if x["state"]=="open"];fe=[[[[x["title"],x["place"],x["quote"],x["url"],key(x["document_id"]) if x.get("document_id") else None,tail(x.get("section_id"))] for x in r["against"]],r["against_note_nb"],r["amendment_nb"],r["coming_nb"],bool(r["checked_by"]),r["responsible"],tail(r["section_id"]) if r["section_id"] else None,r["publisher"],r["written_on"],r["held_on"],r["basis"],(r["harm"] or {}).get("kind"),r["mentions_kommune"]] for r in R]
BI=lst("pending_bills.json");bi=[[[[d["text"],d["url"]] for d in b["documents"]],b["laws"],b["kommune_words"],b["service_words"]] for b in BI]
RG=collections.Counter(r["basis"] for r in R);print(RG,collections.Counter((r["harm"] or {}).get("kind") for r in R),collections.Counter(len(b["laws"]) for b in BI),[b["laws"][:1] for b in BI if b["laws"]][:2])
print("win",put("win.json",{"shard":shard,"forms":forms,"per":B,"tj":tj,"sys":SY,"demo":DM,"feil":fe,"bills":bi})//1000,"KB")
# --- the kommune's own regulations, one file for each fylke
L=collections.defaultdict(dict)
for p in glob.glob(E+"kommune_local/*.json"):
    c=os.path.basename(p)[:4];d=json.load(open(p));L[c[:2]][c]=[[r["title"],r["date"],r["dokid"],[sec(b)[:2]+[b["document_short_title"] or b["document_title"]] for b in r["legal_basis"][:3]]] for r in sorted(d["local_regulations"],key=lambda r:r["date"],reverse=True)]
print("local",[put("lok-%s.json"%k,v)//1000 for k,v in L.items()])

# --- the solutions as rows of their own, and the shelf at Lovdata an act stands on
sol=[];six=json.load(open(W+"six.json"));D=json.load(open(W+"data.json"))
ix=lambda f:[i for i,t in enumerate(tj) if f(t)]
for s,d in DM.items():sol.append([d["t"],0,"Laget av KI",ix(lambda t:t["demo"]==s),"demo",s,"https://forvaltningstvilling.no/demo/%s/"%s,None])
done=set()
nice=lambda o:(o or "Ikke oppgitt").replace(" follo "," Follo ")
for t in tj:
    for g in t["reg"]:
        if (g[3],g[0]) in done:continue
        done.add((g[3],g[0]))
        if g[3] is not None:sol.append([g[0],1,nice(g[1]),ix(lambda u:any(h[3]==g[3] and h[0]==g[0] for h in u["reg"])),"form",g[3],prev[g[3]]["u"],prev[g[3]]["n"]])
for i,s in enumerate(SY):sol.append([s["title"],2,s["owner"],ix(lambda t:i in t["sys"]),"sys",i,s["url"],None])
six["sol"]=sol;put("six.json",six);print("solutions",len(sol),collections.Counter(x[1] for x in sol))
sh={k:d["d"].split("/")[0] for k,d in docs};n=0
for d in D["docs"]:
    if d[1]<2:
        c=sh[("f" if d[1] else "l")+d[4]];del d[5:]
        if c!=("SF" if d[1] else "NL"):d.append(c);n+=1
put("data.json",D);print("other shelves",n)
