import json,urllib.request
D=json.load(open('ws/data.json'));B=[k for k in json.load(open('ws/bydel.json'))["raw"]];print(len(B),B[:3],D["kom"].keys(),{k:type(v).__name__ for k,v in D["kom"].items()})
q={"selection":[{"variableCode":"Region","valueCodes":B},{"variableCode":"Alder","valueCodes":["999D"]},{"variableCode":"ContentsCode","valueCodes":["MedianBtoInnt","MedianGjeld","MedianBtoFormue"]},{"variableCode":"Tid","valueCodes":[str(y) for y in range(2015,2026)]}]}
r=urllib.request.Request("https://data.ssb.no/api/pxwebapi/v2/tables/05854/data?lang=no&outputFormat=json-stat2",json.dumps(q).encode(),{"Content-Type":"application/json","User-Agent":"open-data-reader"})
try:d=json.load(urllib.request.urlopen(r,timeout=40))
except urllib.error.HTTPError as e:print(e.code,e.read()[:600]);raise SystemExit
print(d["id"],d["size"]);R=list(d["dimension"]["Region"]["category"]["index"]);n=d["size"][2]*d["size"][3];o={}
for i,c in enumerate(R):
    v=d["value"][i*n:(i+1)*n];o[c]=[v[0:11],v[11:22],v[22:33]]
json.dump(o,open('ws/bydel2.json','w'));print({c:[x[-1] for x in v] for c,v in o.items() if c.startswith("1103")},sum(v[0][-1] is not None for v in o.values()))
