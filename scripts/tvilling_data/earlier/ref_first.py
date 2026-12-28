import json,urllib.request as u
b={"query":[{"code":"Region","selection":{"filter":"item","values":["0"]}},{"code":"Fiskeslag","selection":{"filter":"item","values":["80"]}},{"code":"ContentsCode","selection":{"filter":"item","values":["Mengde"]}}],"response":{"format":"json-stat2"}}
d=json.load(u.urlopen(u.Request("https://data.ssb.no/api/v0/no/table/07326",data=json.dumps(b).encode(),headers={"User-Agent":"open-data-reader"})))
y=list(d["dimension"]["Tid"]["category"]["index"]);print(y[0],y[-1],d["value"][-3:]);laks=d["value"]
k=json.load(open("kraft.json"));r=lambda L:[None if v is None else round(v/1000,1) for v in L]
import importlib,sys
sys.path=[p for p in sys.path if p not in("",".")]
import openpyxl
A={}
for t in openpyxl.load_workbook("np/a.xlsx",data_only=True)["Fig-data"].iter_rows(values_only=True):
    if isinstance(t[1],int):A[t[1]]=t[7]
    elif isinstance(t[0],int):A[t[0]]=t[6]
B={}
for t in openpyxl.load_workbook("np/b.xlsx",data_only=True)["Fig-data"].iter_rows(values_only=True):
    y0=next((x for x in t if isinstance(x,int) and x>1900),None)
    if y0 and y0>2025:B[y0]=round(sum(x for x in t[4:] if isinstance(x,(int,float)) and x<1000),1)
print(sorted(A.items())[:2],sorted(A.items())[-6:],B)
oil=[round(A[y],1) for y in range(1971,2026)]+[B[y] for y in range(2026,2036)]
ref={"oil":{"name":"Olje og gass, produksjon","unit":"mill. Sm³","y":1971,"v":oil,"last":2025,"src":["Sokkeldirektoratet og Energidepartementet","https://www.norskpetroleum.no/en/production-and-exports/production-forecasts/"]},
"prod":{"name":"Strøm, produksjon","unit":"TWh","y":1950,"v":r(k["ProdTotal"]),"last":2025,"src":["SSB, tabell 08307","https://www.ssb.no/statbank/table/08307"]},
"use":{"name":"Strøm, forbruk","unit":"TWh","y":1950,"v":r(k["Bruttoforbruk"]),"last":2025,"src":["SSB, tabell 08307","https://www.ssb.no/statbank/table/08307"]},
"wind":{"name":"Vindkraft, produksjon","unit":"TWh","y":1950,"v":r(k["VindKraft"]),"last":2025,"src":["SSB, tabell 08307","https://www.ssb.no/statbank/table/08307"]},
"water":{"name":"Vannkraft, produksjon","unit":"TWh","y":1950,"v":r(k["VannKraft"]),"last":2025,"src":["SSB, tabell 08307","https://www.ssb.no/statbank/table/08307"]},
"farm":{"name":"Oppdrettslaks solgt","unit":"1 000 tonn","y":1976,"v":r(laks),"last":2019,"src":["SSB, tabell 07326. Serien stopper i 2019","https://www.ssb.no/statbank/table/07326"]}}
json.dump(ref,open("../ws/lag-ref.json","w"),ensure_ascii=False,separators=(",",":"))
for a,b in ref.items():print(a,len(b["v"]),b["v"][-12:])
