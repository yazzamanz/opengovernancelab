# Power to and from other countries: measured flow on each link (energy-charts.info, Fraunhofer ISE, from ENTSO-E), capacity and availability (NVE-RME), endpoints.
import json,math,datetime as dt,sys
from collections import defaultdict
from zoneinfo import ZoneInfo
F=sys.argv[1];Z=ZoneInfo("Europe/Oslo")
def utm(lat,lon,lon0=15):
    a=6378137;f=1/298.257222101;k0=.9996;e2=f*(2-f);ep=e2/(1-e2);p=math.radians(lat);l=math.radians(lon-lon0);N=a/math.sqrt(1-e2*math.sin(p)**2);T=math.tan(p)**2;C=ep*math.cos(p)**2;A=l*math.cos(p)
    M=a*((1-e2/4-3*e2**2/64-5*e2**3/256)*p-(3*e2/8+3*e2**2/32+45*e2**3/1024)*math.sin(2*p)+(15*e2**2/256+45*e2**3/1024)*math.sin(4*p)-35*e2**3/3072*math.sin(6*p))
    return round(k0*N*(A+(1-T+C)*A**3/6+(5-18*T+T*T+72*C-58*ep)*A**5/120)+500000),round(k0*(M+N*math.tan(p)*(A*A/2+(5-T+9*C+4*C*C)*A**4/24+(61-58*T+T*T+600*C-330*ep)*A**6/720)))
NV25=["NVE-RME, Driften av kraftsystemet 2025","https://www.nve.no/media/20039/driften-av-kraftsystemet2025.pdf"];NV21=["NVE-RME, Driften av kraftsystemet 2021","https://publikasjoner.nve.no/rme_rapport/2022/rme_rapport2022_03.pdf"];SNL=["Store norske leksikon","https://snl.no/kraftutveksling_med_utlandet"]
L=[
 {"id":"dk","api":"Denmark","land":"Danmark","name":"Skagerrak 1–4","what":"Fire sjøkabler","from":"Kristiansand","to":"Tjele","yr":"1977, 1993 og 2014","cap":[1680,1680],"av":[98,98],"p":[[[58.260,7.899],[58.129,8.168],[57.126,9.066],[56.479,9.567]]],"src":[NV25,SNL]},
 {"id":"nl","api":"Netherlands","land":"Nederland","name":"NorNed","what":"Sjøkabel, 580 km","from":"Feda","to":"Eemshaven","yr":"2008","cap":[723,723],"av":[63,67],"note":"Kabelen tåler raske skift i retning dårlig. Siden 2022 er den kjørt med høyst 620 MW mens den venter på utbedring.","p":[[[58.283,6.865],[57.4,6.2],[55.2,5.6],[53.9,6.3],[53.434,6.866]]],"src":[NV25,SNL]},
 {"id":"de","api":"Germany","land":"Tyskland","name":"NordLink","what":"Sjøkabel og linje, 625 km","from":"Tonstad","to":"Wilster","yr":"2020–2021","cap":[1444,1444],"av":[80,83],"note":"Den tyske operatøren setter i perioder ned kapasiteten for å skjerme sitt eget nett.","p":[[[58.668,6.754],[58.266,6.680],[57.0,6.9],[55.2,7.4],[54.1,8.6],[53.919,9.344]]],"src":[NV25,SNL]},
 {"id":"gb","api":"United Kingdom","land":"Storbritannia","name":"North Sea Link","what":"Sjøkabel, om lag 720 km","from":"Kvilldal","to":"Blyth","yr":"2021","cap":[1400,1400],"av":[92,89],"note":"Import til Norge er i perioder satt ned med opptil 200 MW fra mai 2025 til november 2026, av hensyn til det norske nettet.","p":[[[59.517,6.640],[59.2,5.2],[57.6,2.2],[55.9,-0.6],[55.128,-1.51]]],"src":[NV25,SNL]},
 {"id":"se","api":"Sweden","land":"Sverige","name":"Linjene til Sverige","what":"Ni linjer over grensen","from":"Østfold, Nea, Rana og Ofoten","to":"Sverige","yr":None,"cap":[3695,3995],"av":None,"note":"Kapasiteten er den høyeste som ble gitt til markedet i 2021. Det finnes ikke åpne tall for hver linje her, så tallet er summen av alle.","p":[[[59.22,11.35],[58.95,12.1]],[[63.1,11.7],[63.35,12.9]],[[66.1,14.1],[65.6,15.6]],[[68.4,17.4],[67.7,17.8]]],"src":[NV21,SNL]},
 {"id":"fi","api":"Finland","land":"Finland","name":"Linjen til Finland","what":"Én linje","from":"Varangerbotn","to":"Ivalo","yr":None,"cap":[120,120],"av":None,"note":"Store norske leksikon oppgir 70 til 120 MW.","p":[[[70.17,28.55],[69.4,27.8],[68.66,27.55]]],"src":[SNL]}]
T=[];V=defaultdict(list)
for y in range(2015,2027):
    d=json.load(open(f"{F}/ec-{y}.json"));C={c["name"]:c["data"] for c in d["countries"]};T+=d["unix_seconds"]
    for l in L:V[l["id"]]+=C.get(l["api"]) or [None]*len(d["unix_seconds"])
loc=[dt.datetime.fromtimestamp(t,Z) for t in T];last=max(i for i in range(len(T)) if any(V[l["id"]][i] is not None and abs(V[l["id"]][i])>.0005 for l in L))
# the newest quarters hours are sometimes only partly in: take the last where at least four links have a figure other than nought
last=max(i for i in range(len(T)) if sum(V[l["id"]][i] is not None and abs(V[l["id"]][i])>.0005 for l in L)>=4)
def out(l):
    v=V[l["id"]];m={};hr=[]
    for i in range(last+1):
        if v[i] is None:continue
        k=(loc[i].year-2015)*12+loc[i].month-1;e=m.setdefault(k,[0,0]);e[0 if v[i]<0 else 1]+=abs(v[i])/4*1000   # MWh->GWh below
    mon=[[round(m[k][0]/1000,1),round(m[k][1]/1000,1)] if k in m else None for k in range(144)]
    a=last-4*24*7+1
    for h in range(168):
        q=[v[a+4*h+j] for j in range(4)];q=[x for x in q if x is not None];hr.append(round(-sum(q)/len(q)*1000) if q else None)
    y12=[x for x in v[last-4*24*365:last+1] if x is not None];n=len(y12)
    o={k:l[k] for k in("id","land","name","what","from","to","yr","cap","av","src") };o["note"]=l.get("note");o["p"]=[[c for q in p for c in utm(*q)] for p in l["p"]];o["m"]=mon;o["h"]=hr;o["now"]=round(-(v[last] or 0)*1000);o["ut"]=round(sum(x<-.0005 for x in y12)/n*100);o["inn"]=round(sum(x>.0005 for x in y12)/n*100);o["top"]=[round(-min(y12)*1000),round(max(y12)*1000)]
    return o
R={"t":loc[last].isoformat(),"h0":loc[last-4*24*7+1].isoformat(),"links":[out(l) for l in L]};json.dump(R,open("lag-kabel.json","w"),ensure_ascii=False,separators=(",",":"))
for l in R["links"]:
    s=lambda y,j:round(sum(x[j] for x in l["m"][(y-2015)*12:(y-2015)*12+12] if x)/1000,1)
    print(l["land"],l["now"],"ut/inn %",l["ut"],l["inn"],l["top"],[(y,s(y,0),s(y,1)) for y in(2015,2020,2022,2025,2026)])
print(R["t"],{y:round(sum((x[0]-x[1]) for l in R["links"] for x in l["m"][(y-2015)*12:(y-2015)*12+12] if x)/1000,1) for y in range(2015,2027)})
