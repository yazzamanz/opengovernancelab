import re,json,time,urllib.request as u,sys
sys.path.insert(0,"."); 
L="Flusspat Barytt Apatitt Kvarts_kvartsitt_til_silisiummetall Grafitt Nefelinsyenitt Uran Scandium REE Niob Beryll Vismut Sink Kobber Bly Arsen Antimon Wolfram Nikkel Molybden Krom Kobolt Mangan Jern-Titan Titan Jern PGM Soelv Gull".split()
from concurrent.futures import ThreadPoolExecutor as T
def f(l):
    x=u.urlopen(u.Request(f"https://geo.ngu.no/mapserver/KritiskeMineralerWMS?service=WMS&version=1.1.1&request=GetMap&layers={l}&styles=&srs=EPSG:25833&bbox=-100000,6440000,1130000,7950000&width=1230&height=1510&format=application/vnd.google-earth.kml%2Bxml",headers={"User-Agent":"open-data-reader"}),timeout=50).read().decode()
    return l,[tuple(map(float,m)) for m in re.findall(r"<Point>\s*<coordinates>\s*([\d.\-]+),([\d.\-]+)",x)],len(re.findall("<Placemark",x))
with T(3) as p:R=list(p.map(f,L))
for l,a,n in R:print(l,len(a),n,end=" | ")
json.dump({l:a for l,a,n in R},open("min.json","w"))
