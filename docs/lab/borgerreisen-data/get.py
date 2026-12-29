import json,urllib.request,urllib.parse,concurrent.futures as cf
B='https://data.ssb.no/api/pxwebapi/v2/tables/'
def q(t,**v):
    p=[('lang','no'),('outputFormat','json-stat2')]+[('valueCodes[%s]'%k,x) for k,x in v.items()]
    r=urllib.request.Request(B+t+'/data?'+urllib.parse.urlencode(p),headers={'User-Agent':'open-data-reader'})
    try: d=json.load(urllib.request.urlopen(r,timeout=60))
    except urllib.error.HTTPError as e: return t,{'error':e.read()[:200].decode()}
    d['tab']=t;return t,d
Q={
 'dead':('10325',dict(Kjonn='0',Alder='*',ContentsCode='Dode',Tid='2025')),
 'life':('07902',dict(Kjonn='0',AlderX='*',ContentsCode='LevendePerTusen,ForvGjenLevetid',Tid='2025')),
 'birth':('06990',dict(Region='0',AlderMorFodsel1='*',ContentsCode='Levendefodte',Tid='2025')),
 'immi':('09203',dict(Statsborg='000,101',Kjonn='0',Alder='*',ContentsCode='Innvandring,Utvandring',Tid='2025')),
 'move':('05540',dict(Kjonn='1,2',AldGrupp='*',ContentsCode='Flyttinger',Tid='2025')),
 'stud':('08145',dict(Kjonn='0',Alder='*',ContentsCode='Studenter',Tid='2025')),
 'div':('09660',dict(BostedMann='0',ContentsCode='*',Tid='2025')),
 'divb':('05703',dict(ContentsCode='BarnU18',Tid='2025')),
 'wed':('09659',dict(ContentsCode='*',Tid='2025')),
 'weda':('05742',dict(Tid='2025')),
 'own':('14070',dict(Kjonn='0',Alder='*',ContentsCode='Selveier,Andelseier,Leier,HarKjoptSiste',Tid='2025')),
 'ufny':('11742',dict(Alder='*',Uforegrad='00',ContentsCode='UforetygdPers',Tid='2025')),
 'uf':('11828',dict(Kjonn='0',Alder='*',ContentsCode='UforetrygdPers',Tid='2025')),
 'ledig':('14454',dict(Kjonn='0',Alder='15-74',ArbSokNAV='_T,01,02,03',ContentsCode='Arbeidsledige',Tid='2025')),
 'syk':('14787',dict(Alder='*',LandBakgr='tot',ContentsCode='Sykefraversprosent',Tid='2025')),
 'pens':('11730',dict(Kjonn='0',Alder='*',PensjonsGrad='00',ContentsCode='AldPensjonist,AldPensjPros',Tid='2025')),
 'firm':('13702',dict(Alder='000,005',ForetakVer='reg',OrgFormer='0,ENK,AS+ASA',Sektor='ALLE',Overleving='00,01',ContentsCode='Foretak',Tid='2024')),
 'friv':('13826',dict(TypeFrivilligInnsats='01',Alder='*',Kjonn='0',ContentsCode='Andel,Personer',Tid='2025')),
 'hush':('06071',dict(Kjonn='1,2',Alder='*',HusholdType='*',ContentsCode='Personer',Tid='2026')),
 'okon':('05854',dict(Region='0',Alder='*',ContentsCode='*',Tid='2025')),
 'aap':('13086',None),'navn':('10467',None)}
def one(k):
    t,v=Q[k]
    if v is None: return k,None
    m=json.load(open('m'+t+'.json'))
    for d in m['dimension']:
        if d not in v: v[d]='0' if '0' in m['dimension'][d]['category']['index'] else '*'
    return k,q(t,**v)[1]
if __name__=='__main__':
    with cf.ThreadPoolExecutor(6) as p: R=dict(p.map(one,Q))
    json.dump(R,open('raw.json','w'))
    for k,d in R.items():
        if d is None: continue
        if 'error' in d: print(k,'ERR',d['error']);continue
        L=[(x,list(d['dimension'][x]['category']['label'].values())) for x in d['id'] if len(d['dimension'][x]['category']['label'])>1]
        print(k,d['size'],[ (x,l[:12]) for x,l in L][:2],d['value'][:26])
