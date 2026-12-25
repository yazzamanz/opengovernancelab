import json,sys,re
import sys as _s;CODES=_s.argv[1:];sys.argv=['x','figures','1517'];exec(open('/tmp/claude-0/s/585049243484/scratchpad/b635/gate.py').read().split("what,code=")[0])
V,CC=('out',CODES)
for c in CC:
    b=json.load(open(S+V+'/'+c+'.json'));rows=[]
    fill=lambda t:re.sub(r'\{([^{}]+)\}',lambda m:F.of(m[1],c).text,t)
    facts={}
    def add(where,kind,fs,t):
        for i in fs:
            if i not in facts:
                if i in b['facts']:
                    f=b['facts'][i];s=b['sources'][f['source']];facts[i]={'says':f['statement'],'source_words':f.get('passages',[]),'url':f.get('url',s['url'])}
                else: facts[i]={'says':F.of(i,c).statement,'source_words':['SSB'],'url':F.of(i,c).source['url']}
        for x in re.split(r'(?<=[.?!])\s+(?=[A-ZÆØÅ«])',fill(t)): rows.append({'n':len(rows)+1,'where':where,'kind':kind,'sentence':x,'facts':fs})
    h=b['headline'];add('headline',h['kind'],h['facts'],h['text'])
    for s in b['summary']: add('summary',s['kind'],s['facts'],s['text'])
    for x in b['changes']:
        al=x['fact']['facts']+x['here']['facts'];add('change title','fakta',al,x['title']);add('change when','fakta',al,f"{x['when']} ({x['status']})");add('change: '+x['title'],'fakta',x['fact']['facts'],x['fact']['text']);add('change, for this kommune: '+x['title'],x['here']['kind'],x['here']['facts'],x['here']['text'])
    for p in b['patterns']: add('pattern title',p['kind'],p['facts'],p['title']);add('pattern: '+p['title'],p['kind'],p['facts'],p['text'])
    for d in b['decisions']:
        al=list(dict.fromkeys(d['why']['facts']+[f for o in d['options'] for f in o['facts']]));add('decision title','forslag',al,d['title']+' ('+d['when']+')');add('decision why: '+d['title'],d['why']['kind'],d['why']['facts'],d['why']['text'])
        for o in d['options']:
            for k in('title','gives','costs'): add(f"option {k} [{o['field']}: {o['title']}]",'forslag',o['facts'],o[k])
    for u in b['unsure']: add('what AI is unsure of','unsure',[],u)
    json.dump({'facts':facts,'sentences':rows},open(S+f'check/{c}_sentences.json','w'),ensure_ascii=False,indent=1);print(c,len(rows),'sentences',len(facts),'facts')
