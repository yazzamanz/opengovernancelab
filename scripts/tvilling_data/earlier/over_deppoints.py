from ngu import kml
import re,time,json,urllib.request as u
W=(-100000,6440000,1130000,7950000)
D={}
def pts(x):return[(m[0],float(m[1]),float(m[2])) for m in re.findall(r"<name>Forekomster_zoom\.(\d+)</name>\s*<styleUrl>[^<]*</styleUrl>\s*<Point>\s*<coordinates>\s*([\d.\-]+),([\d.\-]+)",x)]
for w in(1000,800,500,410):
    try:
        x=kml("MetallerWMS2","Mineralregistreringstyper",W,w);D["m"]=pts(x);print(w,len(D["m"]));
        if D["m"]:break
    except Exception as e:print(w,repr(e))
    time.sleep(1)
if not D.get("m"):
    # the country in four parts
    o={}
    for b in((-100000,6440000,515000,7195000),(200000,7195000,815000,7950000),(515000,7195000,1130000,7950000)):
        try:
            x=kml("MetallerWMS2","Mineralregistreringstyper",b,500);q=pts(x);print(b,len(q));o.update({i[0]:i for i in q})
        except Exception as e:print(b,repr(e))
        time.sleep(1)
    D["m"]=list(o.values())
D["i"]=pts(kml("IndustrimineralerWMS3","Mineralregistreringstyper",W,1230));D["n"]=pts(kml("NatursteinWMS3","Mineralregistreringstyper",W,615));print({k:len(v) for k,v in D.items()})
json.dump(D,open("dep.json","w"))
import sys;sys.path=[p for p in sys.path if p]
import math
src=open("../ws/kom.py").read();i=src.index("import math\ndef utm");exec(src[i:src.index('print("Oslo')])
X,Y=utm(*D["i"][0][1:]);r=5000
for s in("IndustrimineralerWMS3",):
  for fmt in("application/vnd.ogc.gml","text/plain"):
    try:print(u.urlopen(u.Request(f"https://geo.ngu.no/mapserver/{s}?service=WMS&version=1.1.1&request=GetFeatureInfo&layers=Mineralregistreringstyper&query_layers=Mineralregistreringstyper&styles=&srs=EPSG:25833&bbox={X-300000},{Y-300000},{X+300000},{Y+300000}&width=501&height=501&x=250&y=250&info_format={fmt}&feature_count=3",headers={"User-Agent":"open-data-reader"}),timeout=30).read().decode("utf8","replace")[:1500])
    except Exception as e:print(fmt,repr(e))
