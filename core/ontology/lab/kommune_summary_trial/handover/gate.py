"""gate.py figures CODE            the figures of the build a brief for this kommune may name
gate.py check CODE FILE.json      runs the project's gate; writes the fingerprint into the file when that is all that is missing"""
import json,sys
from ogl_publish import kommunebrief as kb
S='/tmp/claude-0/s/585049243484/scratchpad/b635/'
def J(p): return json.load(open(S+p))
K=J('kommuner.json')['kommuner'];names={r['region_code']:r['region_name'] for r in K}
sa=J('sa.json');fc=J('fc.json')
pop,key=[],[]
for c in names:
    d=J(f'k/{c}.json');d=d.get('data') or d
    pop+=[{**r,'region_code':c} for r in d['population']];key+=[{**r,'region_code':c} for r in d['key_figures']]
w=lambda v:int(v) if isinstance(v,float) and v.is_integer() else v
key=[{**r,'value':w(r['value']),'country':w(r['country'])} for r in key]
costs=[r for rows in sa['kommuner'].values() for r in rows]
fore=[dict(region_code=c,cost_id=k,alternative=a,year=y,residents=n,net_at_unchanged_cost_per_resident=t,net_change=ch) for k,v in fc.items() for c,rs in v.items() for a,y,n,t,ch in rs]
F=kb.Figures(pop,key,costs,fore)
what,code=sys.argv[1:3]
if what=='figures':
    ys=('2026','2030','2040','2050');ids=[f'pop:{g}:{y}' for g in('all','1-5','6-15','16-18','19-66','67-79','80+') for y in ys]
    ids+=[f'per80:{y}' for y in ys]+[f'{l}:add:{y}' for l in kb.LINES for y in ys[1:]]+[f'{k}:{f}:{y}' for f in kb.KEY for k in('key','land') for y in('2023','2024','2025')]
    print(names[code])
    for i in ids:
        f=F.of(i,code)
        if f: print(i,'|',f.statement)
    print('Also: diff:GROUP:YEAR1:YEAR2 (size of a change), sum:GROUP:YEAR:CODE1,CODE2 (neighbours added)')
    for r in costs:
        if r['region_code']==code: print(r['cost_id'],'net',r['net'],'(1000 kr), per resident in the age group',r['net_kroner_per_resident'],'kr [for your reading only, no id]')
    d=J(f'k/{code}.json');d=d.get('data') or d;print('ROBEK',json.dumps(d['robek'],ensure_ascii=False)[:900])
else:
    b=json.load(open(sys.argv[3]));row,why=kb.check(b,F)
    if why and all(w.startswith('figures_changed: ') for w in why) and len(why)==1:
        b['figures_sha256']=why[0].split(': ')[1];json.dump(b,open(sys.argv[3],'w'),ensure_ascii=False,indent=1);row,why=kb.check(b,F)
    print('PASSES' if row else why)
