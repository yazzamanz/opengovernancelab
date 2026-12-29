import json
from get import q
import concurrent.futures as cf
Y=[2023,2016,2009,1998,1975,1954,1940]
J={'navn':('10467',dict(Fornavn='*',ContentsCode='Personer',Tid=','.join(map(str,Y)))),
 'aap':('13086',dict(Kjonn='0',Alder='*',ContentsCode='NyAapMot',Tid='2025')),
 'jobb':('03781',dict(Kjonn='0',Alder='*',Tid='2025',ContentsCode='*')),
 'salg':('08948',dict(EiendomType='B1',ContentsCode='FrittSalg,Hjemmel',Tid='2025K4,2026K1,2026K2,2026K3'))}
with cf.ThreadPoolExecutor(4) as p: R={k:d for k,(t,d) in zip(J,p.map(lambda k:q(J[k][0],**J[k][1]),J))}
json.dump(R,open('raw2.json','w'))
for k,d in R.items():
    if 'error' in d: print(k,d);continue
    print(k,d['size'],[list(v['category']['label'].values())[:16] for v in d['dimension'].values()][1:3],d['value'][:24])
d=R['navn'];L=list(d['dimension']['Fornavn']['category']['label'].items());n=len(Y);ys=list(d['dimension']['Tid']['category']['index'])
for i,y in enumerate(ys):
    for s in '12':
        t=sorted(((d['value'][a*n+i] or 0,l) for a,(c,l) in enumerate(L) if c[0]==s),reverse=True)[:3];print(y,s,t)
