import json
r=json.load(open('raw.json'));H=lambda n,y:r['h'][f'{n}|Timeverk|{y}'] or 0;P=r['pop']
G={'food':['pub2X01_02','pub2X03','pub2X10_12'],'homes':['pub2X41_43'],'care':['pub2X86_88'],'learn':['pub2X85']}
out={k:[] for k in [*G,'things','rest','total']}
for y in range(1970,2026):
    p=(P[str(y)]+P[str(y+1)])/2; u=lambda x:round(x*1e6/p/52,4)
    v={k:sum(H(n,y) for n in ns) for k,ns in G.items()}; v['things']=H('nr23ind',y)-H('pub2X10_12',y); t=H('nr23_6',y); v['rest']=t-sum(v.values()); v['total']=t
    for k in out: out[k].append(u(v[k]))
for k,v in out.items(): print(k,v[0],v[20],v[40],v[55])
json.dump(out,open('hours.json','w'),separators=(',',':'))
q=lambda n,c,y:r['p'][f'{n}|{c}|{y}']
for k,ns in {**G,'things':['nr23ind','-pub2X10_12']}.items():
    s=lambda c,y:sum((-1 if n[0]=='-' else 1)*(q(n.lstrip('-'),c,y)or 0) for n in ns); h=lambda y:sum((-1 if n[0]=='-' else 1)*H(n.lstrip('-'),y) for n in ns)
    print(k,'wages per 100 kr of output',round(100*s('LOKO',2025)/s('Prob',2025)),'output per hour x',round(s('Prob2',2025)/h(2025)/(s('Prob2',1970)/h(1970)),2),'value added/h x',round(s('BNPB2',2025)/h(2025)/(s('BNPB2',1970)/h(1970)),2))
