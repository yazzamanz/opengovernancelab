import json,urllib.request as u,datetime
b={"query":[{"code":"ContentsCode","selection":{"filter":"item","values":["ProdTotal","VannKraft","VindKraft","Import","Eksport","Bruttoforbruk"]}}],"response":{"format":"json-stat2"}}
d=json.load(u.urlopen(u.Request("https://data.ssb.no/api/v0/no/table/08307",data=json.dumps(b).encode(),headers={"User-Agent":"open-data-reader"})))
y=list(d["dimension"]["Tid"]["category"]["index"]);k=list(d["dimension"]["ContentsCode"]["category"]["index"]);v=d["value"];n=len(y)
o={c:v[i*n:(i+1)*n] for i,c in enumerate(k)};json.dump({"y":y,**o},open("kraft.json","w"));print(y[0],y[-1],{c:(z[0],z[-3:]) for c,z in o.items()})
