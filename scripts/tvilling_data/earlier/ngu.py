import re,urllib.request as u
def kml(s,l,box=(-100000,6440000,1130000,7950000),w=1230):
    h=int(w*(box[3]-box[1])/(box[2]-box[0]))
    x=u.urlopen(u.Request(f"https://geo.ngu.no/mapserver/{s}?service=WMS&version=1.1.1&request=GetMap&layers={l}&styles=&srs=EPSG:25833&bbox={','.join(map(str,box))}&width={w}&height={h}&format=application/vnd.google-earth.kml%2Bxml",headers={"User-Agent":"open-data-reader"}),timeout=50).read().decode()
    return x
