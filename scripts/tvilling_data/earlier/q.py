import json,sys,urllib.request,urllib.parse
def get(u,**k):
    if k:u+="?"+urllib.parse.urlencode(k)
    r=urllib.request.Request(u,headers={"User-Agent":"open-data-reader"})
    return json.load(urllib.request.urlopen(r,timeout=60))
