import json,glob,collections,re,hashlib,os
S='/tmp/claude-0/s/585049243484/scratchpad/'
d=json.load(open(S+'dist3/data.json')); D=d['docs']; W=json.load(open(S+'wen/site/tvilling/en/words.json')); EN={**W['text'],**W['shown']}
T={}
for f in glob.glob(S+'dist3/t-*.json'): T.update(json.load(open(f)))
idx={'l'+x[4]:i for i,x in enumerate(D) if x[1]==0}
w=collections.Counter()
for a,b in d['links']: w[b]+=1
win=json.load(open(S+'dist3/win.json')); 
def docof(x): return idx.get('l'+str(x).replace('lov:','').replace('law:',''))
for q in win['tj']:
    for x in q['law']:
        i=docof(x[0]) if x else None
        if i is not None: w[i]+=8
order=sorted(idx,key=lambda k:(k!='l1814-05-17-0',{'in_force':0,'in_force_open':0,'in_force_in_part':0}.get(T[k]['st'],1),-w[idx[k]]))
h=lambda t:hashlib.sha256(t.encode()).hexdigest()[:12]
short={}
for k in idx:
    n=re.sub(r' – .*','',T[k]['n'] or '').strip()
    if n and EN.get(n) : short[n.lower()]=EN[n]
seen=set(); chunks=[]; cur=[]; size=0; meta={}
def flush():
    global cur,size
    if cur: chunks.append(cur); cur=[]; size=0
rank=[]
for k in order:
    v=T[k]; name=re.sub(r' – .*','',v['n'] or v['t']); rows=[]
    for c in v['c']:
        if c[1] and re.search(r'[^\W\d_]{3}',c[1]): rows.append(('heading','',c[1]))
    for s in v['s']:
        if not (s[1] or s[2]): continue
        rows.append((s[0],s[1] or '',s[2] or ''))
    fresh=[]
    for no,t,x in rows:
        key=h(t+'\n'+x)
        if key in seen or not re.search(r'[^\W\d_]{3}',t+x): continue
        seen.add(key); fresh.append((key,no,t,x))
    rank.append((name,w[idx[k]],sum(len(r[2]+r[3]) for r in fresh)))
    n=sum(len(r[2]+r[3])+12 for r in fresh)
    if size and size+n>46000: flush()
    first=True
    for r in fresh:
        L=len(r[2]+r[3])+12
        if size and size+L>46000: flush(); first=True
        cur.append((k,name,first,*r)); first=False; size+=L
flush()
total=0; index=[]
for n,c in enumerate(chunks):
    txt=' '.join(r[5]+' '+r[6] for r in c).lower()
    words=set(re.findall(r"[a-zæøå-]+",txt)); words|={x[:-1] for x in words if x.endswith('s')}
    names=sorted({f'{a} = {b}' for a,b in short.items() if len(a)>6 and (a in words if ' ' not in a else a in txt)})
    out=['NAMES OF ACTS IN THIS PART: '+'; '.join(names),'']
    ids=[]
    for j,(k,name,first,key,no,t,x) in enumerate(c):
        if first or c[j-1][0]!=k: out.append(f'=== {name} ({EN.get(name,"no English name yet")}) ===')
        out.append(f'@@ {j} '+('heading' if no=='heading' else '§ '+str(no)))
        if t: out.append('# '+t)
        if x: out.append(x)
        ids.append([key,bool(t),x.count('\n')+1 if x else 0,k])
    open(f'in/{n:04}.txt','w').write('\n'.join(out)); json.dump(ids,open(f'in/{n:04}.json','w'))
    total+=len('\n'.join(out)); index.append([n,sorted({r[1] for r in c})[:6],len('\n'.join(out))])
json.dump(index,open('index.json','w'),ensure_ascii=False)
print(len(chunks),total); print(rank[:40]); 
a=0
for i,(n,ww,s) in enumerate(rank):
    a+=s
    if i in (20,50,100,150,200,300,450,600,780): print(i,n,ww,a)
