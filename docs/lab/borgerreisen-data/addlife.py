import json,urllib.request,urllib.parse,re
S='/tmp/claude-0/s/585049243484/scratchpad/'
def g(u):return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'open-data-reader'}),timeout=40))
def ask(t,**k):
    q='&'.join('valueCodes[%s]=%s'%(a,urllib.parse.quote(b,safe='*(),')) for a,b in k.items())
    d=g(f'https://data.ssb.no/api/pxwebapi/v2/tables/{t}/data?lang=no&outputFormat=json-stat2&{q}')
    return d
m=g('https://data.ssb.no/api/pxwebapi/v2/tables/13586/metadata?lang=no')['dimension']['KOKfylkesregion0000']['category']['label']
print([x for x in m.items() if x[0].startswith('E')])
T='top(1)'
a=ask('10914',Kjonn='1-2',Alder='*',VarighetFrav='00',NACE='01-99',ContentsCode='ArbUlykker',Tid=T)
v=ask('11628',AntallLovbr='0-9999',Alder='*',ContentsCode='PersOfferVoMi',Tid=T)
p=ask('06683',Adopsjonstype='*',ContentsCode='Adopsjoner',Tid=T)
w=ask('13586',KOKfylkesregion0000='EAFK',ContentsCode='KOSelevlaerlvgo20000',Tid=T)
def ages(d):return dict(zip(d['dimension']['Alder']['category']['index'],d['value']))
A,V=ages(a),ages(v);print(A,V,p['value'],w['value'],[x['dimension']['Tid']['category']['label'] for x in (a,v,p,w)])
sk=[[k,n] for k,n in A.items() if k!='Ialt']
vo=[[k.replace('80-151','80+'),n] for k,n in V.items() if k not in('0-991','0-151','160-991')]
for f in ('pub/life.json','wrt/life.json'):
    try:L=json.load(open(S+f))
    except FileNotFoundError:print('no',f);continue
    L['skade'],L['vold']=sk,vo
    L['ute']=[[x[0],x[2]] for x in L['inn']]
    L['n'].update(skade=A['Ialt'],vold=V['0-151'] or V['0-991'],adopt=sum(p['value']),voksen=w['value'][0])
    json.dump(L,open(S+f,'w'),ensure_ascii=False,separators=(',',':'));print(f,L['n'])
y=ask('14821',Kjonn='0',Alder='*',Aktor='_T',InnvandrKat='A-G',ContentsCode='Pasient',Tid=T);Y=ages(y);print(Y,y['dimension']['Tid']['category']['label'])
for f in ('pub/life.json','wrt/life.json'):
    L=json.load(open(S+f));L['psyk']=[[k,n] for k,n in Y.items() if k!='Ialt'];L['n']['psyk']=Y['Ialt'];json.dump(L,open(S+f,'w'),ensure_ascii=False,separators=(',',':'))
