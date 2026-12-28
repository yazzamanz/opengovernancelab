import re,html,json,subprocess,time,openpyxl,collections,concurrent.futures as cf
s=open("t.html").read();U=sorted(set(re.findall(r'href="(https://ksdigital.no/tjenestene/[^"#]+)"',s)))
SK=("dokumentasjon","felles-mal","segmentsamarbeid","utbredelse","utviklingsprosjekter/$","overgang-til","fiks-digitalt-ledsagerbevis")
P=[]
for u in U:
    if any(re.search(k,u) for k in SK):continue
    r=subprocess.run(["curl","-sSL","-m","40","-A","open-data-reader",u,"-w","\n@@%{http_code} %{url_effective}"],capture_output=True,text=True).stdout
    m=lambda p:(lambda x:html.unescape(re.sub(r"<[^>]+>|\s+"," ",x[1])).strip() if x else None)(re.search(p,r,re.S))
    P.append([u,r.rsplit("@@",1)[1],m(r"<h1[^>]*>(.*?)</h1>") or m(r'og:title" content="([^"]*)'),m(r'name="description" content="([^"]*)') or m(r'og:description" content="([^"]*)'),[html.unescape(re.sub(r"<[^>]+>|\s+"," ",x)).strip()[:260] for x in re.findall(r"<p[^>]*>(.*?)</p>",r,re.S)[:6]]]);time.sleep(.6)
json.dump(P,open("ks.json","w"),ensure_ascii=False,indent=1)
for p in P:print(p[1],"|",p[2],"|",p[3],"|",[x for x in p[4] if len(x)>40][:2])
w=openpyxl.load_workbook("o.xlsx",read_only=True);R=list(w.worksheets[0].iter_rows(values_only=True))
for j in range(max(len(r) for r in R[:3])):print(j,[str(R[k][j])[:70].replace("\n"," ") if j<len(R[k]) else None for k in(0,1,2)],collections.Counter(str(r[j]).strip() for r in R[3:] if j<len(r) and r[j]).most_common(7) if j>4 else "")
