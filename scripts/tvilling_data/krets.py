# The smallest areas SSB counts people in (grunnkretser), 2026: their borders from Kartverket, thinned so that neighbours still meet, with how many live there by age.
import re,json,sys,os,urllib.request
from collections import defaultdict
f='Grunnkretser2026/Basisdata_0000_Norge_25833_Grunnkretser_GML.gml'
P=[];buf=[];on=False
for l in open(f,encoding='utf-8'):
    if '<app:Grunnkrets ' in l:on=True;buf=[]
    if on:buf.append(l)
    if '</app:Grunnkrets>' in l:
        on=False;t=''.join(buf);g=lambda k:(re.search('<app:%s>([^<]*)'%k,t) or [None,''])[1]
        R=[]
        for q in re.findall(r'<gml:posList[^>]*>([^<]*)',t):
            v=q.split();R.append([(round(float(v[i])),round(float(v[i+1]))) for i in range(0,len(v)-1,2)])
        P.append([g('grunnkretsnummer'),g('grunnkretsnavn'),g('kommunenummer'),R])
        if len(P)==1:print(re.sub(r'(posList[^>]*>[^<]{60})[^<]*',r'\1',t)[:1800])
print(len(P),sum(len(r) for p in P for r in p[3]));json.dump(P,open('kr.json','w'),ensure_ascii=False)
