from ngu import kml
import re,time,json,math,urllib.request as u
W=(-100000,6440000,1130000,7950000)
def pts(x):return[(m[0],float(m[1]),float(m[2])) for m in re.findall(r"<name>[A-Za-z_]+\.(\d+)</name>\s*<styleUrl>[^<]*</styleUrl>\s*<Point>\s*<coordinates>\s*([\d.\-]+),([\d.\-]+)",x)]
