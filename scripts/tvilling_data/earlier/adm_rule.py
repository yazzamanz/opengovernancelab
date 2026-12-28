import json,urllib.request as u,collections
def grp(k):
    p=k[:2]
    if k=='0000': return 'ukjent'
    if k[0]=='0': return 'folk'
    if k[0]=='1': return 'ledelse'
    if k in ('2422','2421','3352','3353','3354','3359','2611','2619'): return 'sak'
    if p in ('24','25','33','35') and k not in ('3351','3355'): return 'stotte'
    if k[0]=='4': return 'stotte'
    if p in ('22','23','32','53','54') or k in ('3351','3355','2612','2634','2635','2636','3411','3412','3413') or (p=='34' and k[:3]!='343'): return 'folk'
    if p in ('21','26','31') or k[:3]=='343': return 'fag'
    return 'drift'
def meta(t): return json.load(u.urlopen(f'https://data.ssb.no/api/v0/no/table/{t}'))
def q(t,sel):
    b={'query':[{'code':c,'selection':{'filter':'item','values':v}} for c,v in sel.items()],'response':{'format':'json-stat2'}}
    try: r=json.load(u.urlopen(u.Request(f'https://data.ssb.no/api/v0/no/table/{t}',json.dumps(b).encode(),{'Content-Type':'application/json'})))
    except u.HTTPError as e: print(t,e.code,e.read()[:300]); raise
    import itertools
    ks=[sorted(r['dimension'][d]['category']['index'],key=r['dimension'][d]['category']['index'].get) for d in r['id']]
    return r['id'],{k:v for k,v in zip(itertools.product(*ks),r['value'])}
m=meta('11418')
yr=[x for v in m['variables'] if v['code']=='Yrke' for x in v['values']]
four=[y for y in yr if len(y)==4 and y.isdigit()]
m2=meta('09174'); nr=[v for v in m2['variables'] if v['code'] not in('ContentsCode','Tid')][0]
inds=[(a,b) for a,b in zip(nr['values'],nr['valueTexts']) if a.startswith(('nr24','nr25'))]; print(inds,len(four))
tot=collections.Counter()
ids2,n=q('09174',{nr['code']:[a for a,_ in inds],'ContentsCode':['LKostnader','Timeverk'],'Tid':['2025']})
for sec,pre in(('6100','nr24'),('6500','nr25')):
    ids,d=q('11418',{'MaaleMetode':['11','02'],'Yrke':['0-9']+four,'Sektor':[sec],'Kjonn':['0'],'AvtaltVanlig':['0'],'ContentsCode':['Manedslonn'],'Tid':['2025']})
    iy,im=ids.index('Yrke'),ids.index('MaaleMetode'); g={(k[iy],k[im]):v for k,v in d.items()}
    avg=g['0-9','02'];F=collections.Counter();P=collections.Counter()
    for y in four:
        f=g[y,'11']
        if f: F[grp(y)]+=f;P[grp(y)]+=f*(g[y,'02'] or avg)
    L=sum(v for k,v in n.items() if 'LKostnader' in k and any(str(x)==pre+'_' for x in k)); H=sum(v for k,v in n.items() if 'Timeverk' in k and any(str(x)==pre+'_' for x in k))
    print(sec,'L',L,'H',H,{a:round(L*P[a]/sum(P.values())/1000,1) for a in P},{a:round(H*F[a]/sum(F.values()),1) for a in F})
    for a in P: tot[a]+=L*P[a]/sum(P.values())/1000; tot[a,'h']+=H*F[a]/sum(F.values())
A=('ledelse','sak','stotte');print('admin bn',sum(tot[a] for a in A),'hours',sum(tot[a,'h'] for a in A),{k:round(v,1) for k,v in tot.items()})
