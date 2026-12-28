from q import get
import json,urllib.parse as U
n="https://gis.fiskeridir.no/server/rest/services/"+U.quote("Yggdrasil/Kystnære_fiskeridata")+"/MapServer/1/query";o=[]
while True:
    x=get(n,where="1=1",outFields="*",returnGeometry="true",outSR=25833,resultOffset=len(o),resultRecordCount=1000,maxAllowableOffset=200,f="json")["features"]
    if not x:break
    o+=x
json.dump(o,open("spawnall.json","w"),ensure_ascii=False);print(len(o),sorted(o[0]["attributes"]))
