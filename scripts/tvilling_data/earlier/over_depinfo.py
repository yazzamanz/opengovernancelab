from dep import *
import json
H={"User-Agent":"open-data-reader"}
def info(s,w,h,x,y,b=W,n=800):
    return u.urlopen(u.Request(f"https://geo.ngu.no/mapserver/{s}?service=WMS&version=1.1.1&request=GetFeatureInfo&layers=Mineralregistreringstyper&query_layers=Mineralregistreringstyper&styles=&srs=EPSG:25833&bbox={','.join(map(str,b))}&width={w}&height={h}&x={x}&y={y}&info_format=application/vnd.ogc.gml&feature_count={n}",headers=H),timeout=40).read().decode("utf8","replace")
R={}
for s in("MetallerWMS2","IndustrimineralerWMS3","NatursteinWMS3"):
    o={}
    for x in(3,10,17):
        for y in(3,9,15,21):
            try:t=info(s,20,25,x,y)
            except Exception as e:print(s,x,y,repr(e));continue
            for q in re.findall("<Forekomster_zoom_feature>.*?</Forekomster_zoom_feature>",t,re.S):
                a=dict(re.findall(r"<(\w+)>([^<]*)</\1>",q));o[a["okey"]]=a
    R[s]=o;print(s,len(o),flush=True)
json.dump(R,open("depinfo.json","w"),ensure_ascii=False)
a=next(iter(R["MetallerWMS2"].values()));print(a)
x=u.urlopen(u.Request(a["faktaarkUrl"],headers=H),timeout=30).read().decode("utf8","replace");t=re.sub(r"\s+"," ",re.sub("<[^>]+>"," ",re.sub("(?s)<(script|style).*?</\\1>","",x)));i=t.lower().find("koordinat");print(len(t),t[:500],"...",t[max(0,i-200):i+400])
