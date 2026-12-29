"""e-*.json for a folder with t-*.json, from the parts that pass the check: python3 pack.py DEST"""
import json,glob,sys,re,importlib.util,os
B='/tmp/claude-0/s/585049243484/scratchpad/'; dest=sys.argv[1]
sys.argv=['x','0']; src=open(B+'law/check.py').read().split('E=main()')[0]; g={}; exec(src,g)
DATA={}; EN={}; bad=[]; done=0
for f in sorted(glob.glob(B+'law/out/*.txt')):
    n=int(os.path.basename(f)[:4]); a,oa=g['parse'](f'{B}law/in/{n:04}.txt'); b,ob=g['parse'](f)
    ids=json.load(open(f'{B}law/in/{n:04}.json')); done+=1
    if n>=1000:
        for k,(t,L) in a.items():
            if k in b and len(b[k][1])==len(L) and b[k][1]!=L: DATA[' '.join(ids[k].split()) if '\n' not in ids[k] else ids[k]]='\n'.join(b[k][1])
        continue
    for k,(t,L) in a.items():
        if k not in b or len(b[k][1])!=len(L) or (t is None)!=(b[k][0] is None): bad.append((n,k)); continue
        EN[ids[k][0]]=[b[k][0] or '','\n'.join(b[k][1])]
import hashlib
h=lambda t:hashlib.sha256(t.encode()).hexdigest()[:12]
tot=hit=0; full=0; laws=0
for f in glob.glob(dest+'/t-*.json'):
    T=json.load(open(f)); out={}
    for k,v in T.items():
        if k[0]!='l': continue
        s={}; c={}; need=0
        for j,x in enumerate(v['s']):
            if not (x[1] or x[2]) or not re.search(r'[^\W\d_]{3}',(x[1] or '')+(x[2] or '')): continue
            need+=1; e=EN.get(h((x[1] or '')+'\n'+(x[2] or '')))
            if e: s[j]=e
        for j,x in enumerate(v['c']):
            e=EN.get(h('\n'+(x[1] or '')))
            if e: c[j]=e[1]
        tot+=need; hit+=len(s); laws+=1; full+=need==len(s)
        if s or c: out[k]={'s':s,'c':c}
    json.dump(out,open(f.replace('/t-','/e-'),'w'),ensure_ascii=False,separators=(',',':'))
print(f'{done} parts, {hit} of {tot} sections, {full} of {laws} laws whole, {len(bad)} pieces left out',bad[:10])

json.dump(DATA,open(dest+'/e-data.json','w'),ensure_ascii=False,separators=(',',':')); print(len(DATA),'texts beside the laws')

json.dump({"generated_by":"Claude Opus 5.6","generated_on":"2026-12-29","review_status":"unreviewed","about":"The laws of Norway and the texts beside them in English. A draft by AI: nobody has checked it.","law":EN,"beside":DATA},open(B+'law/english.json','w'),ensure_ascii=False,separators=(',',':'))
