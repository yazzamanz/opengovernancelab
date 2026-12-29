import json,glob,re,collections
S='/tmp/claude-0/s/585049243484/scratchpad/'
W=json.load(open(S+'wen/site/tvilling/en/words.json')); have=set(W['text'])|set(W['shown'])
N=re.compile(r"[æøåÆØÅ]|\b(og|av|ikke|er|som|til|med|det|den|fra|har|kan|skal|eller|en|et|i|om|ved|for|lov|loven|forskrift|forskriften|Skjema|Søknad|Melding)\b")
R=collections.OrderedDict(); SKIP=re.compile(r"(^|\.)(id|tl|k|slug|code|sort|stid)(\[|$|\.)|\.services\[\]\[4\]|\.docs\[\]\[4\]|\.eu\[|\.kom\.|stack\[\]\[0\]|\.pg\[")
def walk(x,p,f):
    if isinstance(x,str):
        t=x.strip()
        if len(t)>=6 and t not in have and N.search(t) and not re.match(r'https?:|\{',t) and not re.fullmatch(r'[a-z0-9_:.-]+',t) and not SKIP.search(p): R.setdefault(t,f+p)
    elif isinstance(x,list):
        for i,y in enumerate(x): walk(y,p+('['+str(i)+']' if len(x)<14 and not isinstance(y,dict) else '[]'),f)
    elif isinstance(x,dict):
        big=len(x)>40
        for k,y in x.items(): walk(y,p+('.*' if big else '.'+str(k)),f)
for b in ('win','six','losninger','liv','org','budsjett','base','qol','life','oil','om','km','bydel2','data'):
    try: walk(json.load(open(S+f'dist4/{b}.json')),'',b)
    except FileNotFoundError: print('no',b)
c=collections.Counter()
for t,p in R.items(): c[re.sub(r'\[\d*\]','[]',p)]+=len(t)
print(len(R),sum(map(len,R)),c.most_common(45))
chunks=[];cur=[];n=0
for t,p in R.items():
    if n+len(t)+10>42000: chunks.append(cur);cur=[];n=0
    cur.append((t,p)); n+=len(t)+10
chunks.append(cur)
for i,c in enumerate(chunks):
    out=[];last=None
    for j,(t,p) in enumerate(c):
        if p!=last: out.append(f'=== from {p} ==='); last=p
        out+= [f'@@ {j}']+[l.rstrip() for l in t.split('\n') if l.strip()]
    open(f'in/{1000+i:04}.txt','w').write('\n'.join(out)); json.dump([t for t,_ in c],open(f'in/{1000+i:04}.json','w'),ensure_ascii=False)
print(len(chunks))
