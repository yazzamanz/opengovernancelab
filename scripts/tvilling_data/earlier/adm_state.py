import os
import json
from ssb_pxweb import public_work
exec(open(os.environ["TVILLING_WORK"]+"/adm/rule.py").read().split("def meta")[0])
r=public_work.read("2026-12-28T09:30:00Z")
lines=[l for l in open(os.environ["TVILLING_WORK"]+"/nbwne/ssb/ssb_state_services.jsonl") if '"public_work"' not in l]
open(os.environ["TVILLING_WORK"]+"/adm/state.jsonl","w").write("".join(lines)+"".join(json.dumps(x,ensure_ascii=False,sort_keys=True)+"\n" for x in r))
codes=sorted({x["cell"]["Yrke"] for x in r if x["line"]=="occupations"}-{"0-9"})
P="core/publish/drafts/model_drafts.jsonl"
old=[l for l in open(P) if '"occupation_group"' not in l]
open(P,"w").write("".join(old)+"".join(json.dumps({"id":"occupation-"+c,"kind":"occupation_group","written_on":"2026-12-27","generated_by":{"model":"Claude Opus","version":"5.6"},"review_status":"unreviewed","code":c,"group_id":grp(c)},ensure_ascii=False)+"\n" for c in codes))
print(len(codes))
from ogl_publish import overhead as o
y=o.year_of(r);sp=o.spending_rows(r,y);oc=o.occupation_rows(r,{c:{"group_id":grp(c)} for c in codes},y)
for s in sp: print(s["id"],s["million_kroner"],s["million_hours"],end="; ")
print();print(len(oc),o.groups_of(oc)); print([(s["id"],s["year"],s["full_time"],s["administration"],s["counted"]) for s in o.service_rows(r)])
