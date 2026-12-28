from q import get
import json
from concurrent.futures import ThreadPoolExecutor as T
N="https://kart.nve.no/enterprise/rest/services";F="https://gis.fiskeridir.no/server/rest/services"
import urllib.parse as U
J={"trans":(N+"/Nettanlegg4/MapServer/0","1=1","navn,spenning_kv,driftsattaar",1,100),
"sea":(N+"/Nettanlegg4/MapServer/3","spenning_kv>=132","navn,spenning_kv,driftsattaar",1,100),
"wind":(N+"/Vindkraft2/MapServer/0","1=1","anleggsnr,anleggnavn,effekt_mw_idrift,forventetproduksjon_gwh,antallturbiner,forsteidriftdato,kommune,status",1,0),
"windnew":(N+"/Vindkraft2/MapServer/1","1=1","anleggsnr,anleggnavn,effekt_mw,forventetproduksjon_gwh,kommune,status",1,0),
"hydro":(N+"/Vannkraft1/MapServer/0","1=1","vannkraftverknr,vannkraftverknavn,vannkraftverktype,status,idriftsattaar,maksytelse_mw,kommunenummer,kommunenavn,vassdragsnr",1,0),
"farm":(F+"/fiskeridirWMS_akva/MapServer/3","1=1","loknr,navn,status_lokalitet,klareringsdato,kapasitet_lok,kapasitet_unittype,plassering,vannmiljo,kommunenr,kommune,til_arter,til_formaal,til_produksjonsform,prodareacode,lokalitet_url_ekstern",1,0),
"area":(F+"/fiskeridirWMS_akva/MapServer/7","1=1","id,name,status",1,400),
"active":(F+"/"+U.quote("Yggdrasil/Kystnære_fiskeridata")+"/MapServer/3","1=1","*",1,200),
"passive":(F+"/"+U.quote("Yggdrasil/Kystnære_fiskeridata")+"/MapServer/4","1=1","*",1,200),
"spawn":(F+"/"+U.quote("Yggdrasil/Kystnære_fiskeridata")+"/MapServer/11","1=1","*",1,200)}
def run(k):
    u,w,f,g,o=J[k];out=[];off=0
    try:
        while True:
            a=dict(where=w,outFields=f,returnGeometry="true",outSR=25833,resultOffset=off,resultRecordCount=1000,f="json")
            if o:a["maxAllowableOffset"]=o
            x=get(u+"/query",**a)
            if"features" not in x:return k,x
            out+=x["features"];off+=len(x["features"])
            if not x["features"] or not x.get("exceededTransferLimit"):break
        json.dump(out,open(k+".json","w"),ensure_ascii=False);return k,len(out),str(out[0])[:300]
    except Exception as e:return k,repr(e)
with T(5) as p:
    for r in p.map(run,J):print(r)
