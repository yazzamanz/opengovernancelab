import json
from get import q
S='/tmp/claude-0/s/585049243484/scratchpad/'
_,n46=q('10467',Fornavn='*',ContentsCode='Personer',Tid='1946')
_,job=q('03781',Kjonn='1,2',Alder='*',ContentsCode='Personer',Tid='2025')
R=json.load(open('raw.json'));R2=json.load(open('raw2.json'))
def lab(d,x):return list(d['dimension'][x]['category']['label'].values())
def codes(d,x):
    ix=d['dimension'][x]['category']['index'];return sorted(ix,key=ix.get) if isinstance(ix,dict) else ix
L=list(n46['dimension']['Fornavn']['category']['label'].items());print(sorted(((n46['value'][i] or 0,l) for i,(c,l) in enumerate(L) if c[0]=='2'),reverse=True)[:3],sorted(((n46['value'][i] or 0,l) for i,(c,l) in enumerate(L) if c[0]=='1'),reverse=True)[:3])
print(codes(job,'Alder'),job['id'],job['value'])
d=json.load(open(S+'d14740.json'));ids=d['id'];sz=d['size'];st=[1]*6
for i in range(4,-1,-1):st[i]=st[i+1]*sz[i+1]
ix={k:d['dimension'][k]['category']['index'] for k in ids};v=d['value']
g=lambda s,a,y:v[st[0]*ix['Kjonn'][s]+st[1]*ix['Alder'][a]+st[3]*ix['Framskriv']['MMM']+st[5]*ix['Tid'][str(y)]]
ages=sorted(ix['Alder'],key=ix['Alder'].get)
pop=[[g('1',a,y)+g('2',a,y) for a in ages] for y in range(2026,2061)]
def ser(k,dim,skip=0):
    e=R[k];c=codes(e,dim);return dict(zip(c,e['value']))
life=R['life']['value']
o={'y':2026,'pop':pop,'live':[life[2*i] for i in range(106)],'left':[life[2*i+1] for i in range(106)],
 'dead':R['dead']['value'],'birth':[[15+i,x or 0] for i,x in enumerate(R['birth']['value'])]}
b=R['birth'];print('fødte',sum(x or 0 for x in b['value']),lab(b,'AlderMorFodsel1')[-3:]);
im=R['immi'];ac=codes(im,'Alder');n=len(ac)
# value order Statsborg,Kjonn,Alder,Contents,Tid
print(ac)
F=lambda s,a,c:im['value'][(s*n+a)*2+c] or 0
o['inn']=[[c,F(0,a,0)+F(1,a,0),F(0,a,1)+F(1,a,1)] for a,c in enumerate(ac)]
mv=R['move'];mc=codes(mv,'AldGrupp');o['move']=[[c,mv['value'][i]+mv['value'][15+i]] for i,c in enumerate(mc)]
o['stud']=[[c,x] for c,x in zip(codes(R['stud'],'Alder'),R['stud']['value'])]
o['uf']=[[int(c),x] for c,x in zip(codes(R['uf'],'Alder'),R['uf']['value']) if '-' not in c]
o['aap']=[[int(c),x] for c,x in zip(codes(R2['aap'],'Alder'),R2['aap']['value']) if '-' not in c]
o['ufny']=[[c,x] for c,x in zip(codes(R['ufny'],'Alder'),R['ufny']['value'])]
o['syk']=[[c,x] for c,x in zip(lab(R['syk'],'Alder'),R['syk']['value'])]
o['pens']=[[c,x] for c,x in zip(codes(R['pens'],'Alder'),R['pens']['value'][::2])]
o['jobb']=[[c,job['value'][i]+job['value'][len(codes(job,'Alder'))+i]] for i,c in enumerate(codes(job,'Alder'))] if job['id'][0]=='Kjonn' else [[c,job['value'][2*i]+job['value'][2*i+1]] for i,c in enumerate(codes(job,'Alder'))]
ow=R['own'];o['eier']=[[c]+ow['value'][i*4:i*4+3] for i,c in enumerate(codes(ow,'Alder'))]
fr=R['friv'];o['styre']=[[c]+fr['value'][i*2:i*2+2] for i,c in enumerate(codes(fr,'Alder'))]
h=R['hush'];ha=codes(h,'Alder');hl=lab(h,'HusholdType');o['bor']={a:[(h['value'][i*11+k] or 0)+(h['value'][(4+i)*11+k] or 0) for k in range(11)] for i,a in enumerate(ha)};o['born']=hl
ok=R['okon'];ol=lab(ok,'ContentsCode');w=len(ol);o['okon']={c:{'inntekt':ok['value'][i*w+7],'gjeld_snitt':ok['value'][i*w+6],'innskudd':ok['value'][i*w+11]} for i,c in enumerate(codes(ok,'Alder'))}
sa=R2['salg']['value']
o['n']={'fodt':sum(x or 0 for x in b['value']),'dod':sum(x or 0 for x in R['dead']['value']),'gift':R['wed']['value'][0],'skilt':R['div']['value'][0],'skiltbarn':R['divb']['value'][0],'student':R['stud']['value'][0],'ufor':R['ufny']['value'][0],'aap':R2['aap']['value'][0],'foretak':R['firm']['value'][0],'enk':R['firm']['value'][2],'bolig':sum(sa[:4]),'ledig':[x*1000 for x in R['ledig']['value']],'styre':fr['value'][1]*1000,'inn':sum(x[1] for x in o['inn']),'ut':sum(x[2] for x in o['inn']),'flytt':sum(x[1] for x in o['move'])}
o['giftalder']=R['weda']['value'][0:3]+R['weda']['value'][5:8]
o['navn']=[[3,'Emma',2023],[10,'William',2016],[17,'Emil',2009],[28,'Ida',1998],[51,'Thomas',1975],[72,'Anne',1954],[80,None,1946]]
o['read']='2026-12-29'
print(json.dumps({k:x for k,x in o.items() if k not in('pop','live','left','dead','birth','uf','aap')},ensure_ascii=False)[:3500])
json.dump(o,open(S+'pub/life.json','w'),separators=(',',':'),ensure_ascii=False)
