import json,re,html,urllib.request as u
from concurrent.futures import ThreadPoolExecutor as T
R=json.load(open("depinfo.json"));H={"User-Agent":"open-data-reader"}
def f(a):
    s,o=a
    for t in range(2):
        try:
            x=u.urlopen(u.Request(o["faktaarkUrl"],headers=H),timeout=30).read().decode("utf8","replace");break
        except Exception as e:x=None
    if not x:return None
    t=html.unescape(re.sub(r"\s+"," ",re.sub("<[^>]+>"," ",re.sub(r"(?s)<(script|style).*?</\1>","",x)))).replace("\xad","")
    g=lambda p:(re.search(p,t) or [None,None])[1]
    return[s,o["name"],g(r"Øst \(UTM\) (\d+)"),g(r"Nord \(UTM\) (\d+)"),g(r"UTM-sone (\d+)"),g(r"Grader øst ([\d.]+)"),g(r"Grader nord ([\d.]+)"),g(r"Kommune (.+?) \(\d{4}\)"),o["raastoffbetydning"],o["webcom_ntext"],o["websub_ntext"],g(r"Aktivitet (.+?)(?: Rapporterte| Fra | Produkt| Driftsperiode| Prøvetaking| Historisk| Gruve| Reserver|  |$)"),o["okey"],t[t.find("Produksjon Aktivitet"):][:260]]
J=[(s,o) for s in R for o in R[s].values()]
with T(5) as p:L=list(p.map(f,J))
json.dump(L,open("sheets.json","w"),ensure_ascii=False);print(len(L),sum(x is None for x in L))
import collections as C
ok=[x for x in L if x];print(sum(x[5] is None for x in ok),C.Counter(x[8] for x in ok),C.Counter((x[11] or "")[:40] for x in ok).most_common(25));print([x[13] for x in ok[:3]])
