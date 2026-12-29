"""python3 check.py N : is out/N.txt a whole translation of in/N.txt?"""
import sys,re,json
n=int(sys.argv[1]); B='/tmp/claude-0/s/585049243484/scratchpad/law/'
def parse(p):
    R={}; order=[]
    cur=None
    for l in open(p,encoding='utf-8').read().split('\n'):
        m=re.fullmatch(r'@@ (\d+)( .*)?',l.rstrip())
        if m: cur=int(m[1]); order.append(cur); R[cur]=[]
        elif cur is not None and not l.startswith('=== '): R[cur].append(l.rstrip())
    out={}
    for k,L in R.items():
        while L and not L[-1]: L.pop()
        t=None
        if L and L[0].startswith('# '): t=L[0][2:]; L=L[1:]
        out[k]=(t,L)
    return out,order
nums=lambda s:sorted(x for x in re.findall(r'\d+',re.sub(r'(?<=\d)[ \u00a0,.](?=\d{3}(?!\d))','',s)))
def main():
    a,oa=parse(f'{B}in/{n:04}.txt')
    try: b,ob=parse(f'{B}out/{n:04}.txt')
    except FileNotFoundError: return ['no file out/%04d.txt'%n]
    E=[]
    if ob!=oa:
        E.append(f'the numbers after @@ are not the same: missing {[x for x in oa if x not in b][:20]}, twice or unknown {[x for x in ob if ob.count(x)>1 or x not in a][:20]}')
    for k,(t,L) in a.items():
        if k not in b: continue
        u,M=b[k]
        if (t is None)!=(u is None): E.append(f'@@ {k}: the title line (# ) should be '+('there' if t else 'gone'))
        if len(L)!=len(M): E.append(f'@@ {k}: {len(L)} lines in Norwegian, {len(M)} in English')
        x,y=' '.join(L+[t or '']),' '.join(M+[u or ''])
        if x.count('§')!=y.count('§'): E.append(f'@@ {k}: § stands {x.count("§")} times in Norwegian, {y.count("§")} in English')
        p,q=nums(x),nums(y)
        if p!=q:
            d=[z for z in p if p.count(z)>q.count(z)]; e=[z for z in q if q.count(z)>p.count(z)]
            if d or e: E.append(f'@@ {k}: figures gone {sorted(set(d))[:8]}, figures new {sorted(set(e))[:8]}')
        if len(x)>200 and not .55<len(y)/len(x)<1.75: E.append(f'@@ {k}: the length is {len(y)/len(x):.2f} of the Norwegian')
        if len(x)>80 and x==y and re.search(r'\b(og|ikke|skal|eller)\b',x): E.append(f'@@ {k}: still Norwegian')
    return E
E=main()
print('OK' if not E else f'{len(E)} to look at:\n'+'\n'.join(E[:60]))
