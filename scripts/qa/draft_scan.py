"""Scan new model-draft rows of a PR before a verdict (QA kit, lesson of 1 Jan 2027).

Usage: python3 scripts/qa/draft_scan.py <base ref> <head ref>
Reads the rows the head adds to core/publish/drafts/model_drafts.jsonl. It prints:
- every e-mail address anywhere in a row, quoted passages included (the build's privacy check stops on any);
- saving and "live" words in the model's own text (passages and sources left out, since they quote a source);
- capitalised multi-word names in the model's own text, for a person to look at.
E-mail addresses are printed with the local part hidden.
"""
import collections, json, re, subprocess, sys

base, head = sys.argv[1], sys.argv[2]
diff = subprocess.run(["git", "diff", f"{base}...{head}", "--", "core/publish/drafts/model_drafts.jsonl"], capture_output=True, text=True).stdout
rows = [json.loads(l[1:]) for l in diff.splitlines() if l.startswith("+{")]
print(len(rows), "rows", dict(collections.Counter((r.get("kind"), r.get("review_status")) for r in rows)))
MAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[a-z]{2,}")
WORDS = re.compile(r"\b(innsparing\w*|besparelse\w*|spar(er|t|ing)\b|sanntid|synkronisert|rangert|verst)\b", re.I)
NAME = re.compile(r"\b([A-ZÆØÅ][a-zæøåé]+(?:\s[A-ZÆØÅ][a-zæøåé]+)+)")

def own(o):
    if isinstance(o, str):
        yield o
    elif isinstance(o, dict):
        for k, v in o.items():
            if k not in ("passages", "sources"):
                yield from own(v)
    elif isinstance(o, list):
        for v in o:
            yield from own(v)

names, bad = collections.Counter(), 0
for r in rows:
    whole = json.dumps(r, ensure_ascii=False)
    for m in MAIL.finditer(whole):
        bad += 1
        print("E-MAIL (the build stops):", r.get("id"), "***@" + m.group(0).split("@")[1])
    for s in own(r):
        for m in WORDS.finditer(s):
            print("word:", r.get("id"), "|", s[:160])
        names.update(m.group(1) for m in NAME.finditer(s))
print("names:", [k for k, _ in names.most_common(80)])
sys.exit(1 if bad else 0)
