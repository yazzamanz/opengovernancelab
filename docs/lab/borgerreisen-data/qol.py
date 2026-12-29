import json,urllib.request,urllib.parse,itertools,datetime,concurrent.futures as cf
S='/tmp/claude-0/s/585049243484/scratchpad/'
def g(u):return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'open-data-reader'}),timeout=60))
def ask(t,**k):
    return g(f'https://data.ssb.no/api/pxwebapi/v2/tables/{t}/data?lang=no&outputFormat=json-stat2&'+'&'.join('valueCodes[%s]=%s'%(a,urllib.parse.quote(b,safe='*(),')) for a,b in k.items()))
def cells(d):
    ids=d['id'];cs=[list(d['dimension'][i]['category']['index']) for i in ids]
    for c,v in zip(itertools.product(*cs),d['value']): yield dict(zip(ids,c)),v
AGE=['18+','18-24','25-44','45-66','67-79','80+']
# table by kind of group: satisfaction, meaning, loneliness ; variable ; codes->key
G=[('Alder',{a:'a'+a for a in AGE},('13762','13790','14597'),{'Kjonn':'0'}),
   ('OkonomiskStatus',{'11':'job','20':'led','52':'ufo','31':'stu','42':'pen'},('13765','13793','14616'),{}),
   ('HelseSituasjon',{'01':'syk','02':'psy'},('13768','13796','14619'),{}),
   ('LandBakgr',{'05':'inn'},('13767','13795','14618'),{}),
   ('Samlivsform',{'1':'ale','2':'for','4':'bar'},('13766','13794','14617'),{'Alder':'18+'})]
YEARS=[str(y) for y in range(2020,2027)]
V={};N={};up={}
def one(a):
    (var,codes,tabs,fix),k=a
    t=tabs[k]
    if k==0:d=ask(t,**{var:','.join(codes),'Tilfredshet':'*','ContentsCode':'AndelLavTilf,Gjsn,AntallSvar','Tid':'*'},**fix)
    elif k==1:d=ask(t,**{var:','.join(codes),'Mening':'01,02,04','ContentsCode':'AndelLavSkar,Gjsn,AntallSvar','Tid':'*'},**fix)
    else:d=ask(t,**{var:','.join(codes),'ContentsCode':'Ensomhet01,AntallSvar','Tid':'*'},**fix)
    return a,t,d
SIDE={'01':'liv','02':'fys','03':'psy','04':'sted','05':'fri','06':'pen','07':'ven'};MEN={'01':'opt','02':'men','04':'mes'}
with cf.ThreadPoolExecutor(3) as p:
    for ((var,codes,tabs,fix),k),t,d in p.map(one,[(x,k) for x in G for k in range(3)]):
        up[t]=d.get('updated','')[:10]
        for c,v in cells(d):
            s=SIDE[c['Tilfredshet']] if k==0 else MEN[c['Mening']] if k==1 else 'ens'
            kind={'Gjsn':'m','AntallSvar':'n'}.get(c['ContentsCode'],'l')
            V.setdefault(kind,{}).setdefault(s,{}).setdefault(codes[c[var]],{})[c['Tid']]=v
out={'years':YEARS,'updated':up,'tables':[x[2] for x in G]}
for kind in 'lmn':
    out[kind]={s:{g_:[r.get(y) for y in YEARS] for g_,r in R.items()} for s,R in V[kind].items()}
del out['n'];out['n']={g_:max(x for x in [r.get('2026')] ) for g_,r in V['n']['liv'].items()}
out['read']=str(datetime.date.today())
for f in ('pub/qol.json','wrt/qol.json'):json.dump(out,open(S+f,'w'),ensure_ascii=False,separators=(',',':'))
for s in out['l']:print(s,{k:v[-1] for k,v in out['l'][s].items()})
print('m liv',out['m']['liv'],out['n'],up)
