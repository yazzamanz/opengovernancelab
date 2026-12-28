# What each law pays out or brings in, by the ties an AI proposed between budget lines and laws, and what each ministry was granted. Every budget line is counted once per law.
import json
X="../exne/data/";D=json.load(open("data.json"));sb=json.load(open(X+"state_budget.json"));T=json.load(open(X+"budget_ties.json"));py=json.load(open(X+"pyramid.json"))["budget"]
IX={"law:"+d[4]:i for i,d in enumerate(D["docs"]) if d[1]==0};pay={}
for side,lines in(("spending",sb["spending_lines"]),("income",sb["income_lines"])):
    for t in T:
        if t["side"]!=side:continue
        i=IX.get(t["document_id"])
        if i is None:print("no law",t["document_id"]);continue
        P={p["post"] for p in t["posts"]} if t["posts"] else None;n=0
        for l in lines:
            if l["chapter"].zfill(4)==t["budget_chapter"] and(P is None or l["post"] in P):
                pay.setdefault(i,{}).setdefault(side,{})[(l["chapter"],l["post"],l["post_title"])]=(l["before"],l["now"]);n+=1
        if not n:print("no lines",t["id"])
s=lambda m:[round(sum(v[k] or 0 for v in m.values())/1e9,3) for k in(0,1)]
D["pay"]={i:[s(v.get("spending",{})),s(v.get("income",{}))] for i,v in pay.items()}
D["grant"]=[round((x or 0)/1e9,3) for x in py["amounts"]];D["grantm"]=json.load(open(X+"pyramid.json"))["ministries"]
json.dump(D,open("data.json","w"),ensure_ascii=False,separators=(",",":"))
for i,v in sorted(D["pay"].items(),key=lambda q:-max(q[1][0][1],q[1][1][1]))[:14]:print(D["docs"][i][0],v)
print(D["grantm"]);print(D["dep"])
