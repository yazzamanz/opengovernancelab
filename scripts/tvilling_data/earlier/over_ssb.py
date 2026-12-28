import json,urllib.request as u
def g(t,q):
    return json.load(u.urlopen(u.Request("https://data.ssb.no/api/v0/no/table/"+t,data=json.dumps({"query":q,"response":{"format":"json-stat2"}}).encode() if q is not None else None,headers={"User-Agent":"open-data-reader"}),timeout=60))
for t in("14091","14489","14092","14093"):
    m=g(t,None)
    print(t,[(v["code"],len(v["values"]),v["valueTexts"][:24] if v["code"]!="Tid" else v["values"][-1]) for v in m["variables"]])
    d=g(t,[]);json.dump(d,open("ssb"+t+".json","w"))
