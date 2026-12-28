# Words in the whole text of each law and regulation, from Lovdata's own open files; notes about changes and the data sheet at the top are left out.
import json,re,tarfile
from html.parser import HTMLParser
W=re.compile(r"[^\W\d_]+(?:[-’'][^\W\d_]+)*")
class T(HTMLParser):
    VOID={"br","img","hr","col","meta","link","input","wbr"}
    def __init__(s):super().__init__();s.o=[];s.st=[];s.main=0;s.skip=0
    def handle_starttag(s,t,a):
        if t in s.VOID:s.o.append(" ");return
        c=dict(a).get("class") or "";m=t=="main";k=t in("header","script","style") or "changesToParent" in c or "footnote" in c.lower() and False
        s.st.append((t,m,k));s.main+=m;s.skip+=k;s.o.append(" ") if t not in("em","i","b","strong","a","span","sup","sub") else 0
    def handle_endtag(s,t):
        if t in s.VOID:return
        while s.st:
            u,m,k=s.st.pop();s.main-=m;s.skip-=k
            if u==t:break
    def handle_data(s,d):
        if s.main and not s.skip:s.o.append(d)
import sys
D=json.load(open("ws/data.json"));IX={d[4]:i for i,d in enumerate(D["docs"]) if d[1]<2};old=D["wc"];wc=[0]*len(old);miss=0;seen=set();ex=0
for f in("nlod/gjeldende-lover.tar.bz2","nlod/gjeldende-sentrale-forskrifter.tar.bz2"):
    with tarfile.open(f) as z:
        for m in z:
            if not m.isfile() or not m.name.endswith((".xml",".html")):continue
            n=re.search(r"(\d{4})(\d\d)(\d\d)-(\d+)(?:-(\w+))?\.",m.name)
            if not n:print("?",m.name);continue
            k="%s-%s-%s-%d"%(n[1],n[2],n[3],int(n[4]));k=k if k in IX else k+"-"+(n[5] or "")
            raw=z.extractfile(m).read().decode("utf8","replace")
            if ex<1:ex+=1;print(m.name,re.findall(r"<(?:main|header|article)[^>]*>",raw)[:5])
            if k not in IX:miss+=1;continue
            t=T();t.feed(raw);wc[IX[k]]=len(W.findall("".join(t.o)));seen.add(k)
L=[wc[i] for i in IX.values()];print("files not in data",miss,"docs without a file",len(IX)-len(seen),[k for k in IX if k not in seen][:5],"zero",L.count(0))
s=lambda a,q:sum(a[i] for i,d in enumerate(D["docs"]) if d[1]==q);print("laws",s(old,0),s(wc,0),"regs",s(old,1),s(wc,1))
i=[j for j,d in enumerate(D["docs"]) if d[0]=="Folketrygdloven"][0];print(old[i],wc[i])
json.dump(wc,open("ws/wc2.json","w"))
