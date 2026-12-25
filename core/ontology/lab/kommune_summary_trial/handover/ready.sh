#!/bin/bash
# ready.sh CODE... : cuts the text into sentences, runs the gate and looks every quote up in its source
B=/tmp/claude-0/s/585049243484/scratchpad/b635; cd /home/user/opengovernancelab
for c in "$@"; do .venv/bin/python $B/sent_b1.py $c; .venv/bin/python $B/gate.py check $c $B/out/$c.json | tail -3
python3 -c "import json;json.dump(json.load(open('$B/out/$c.json')),open('$B/q$c.jsonl','w'),ensure_ascii=False)"
NODE_PATH=$(npm root -g) node scripts/source_passages.mjs $B/q$c.jsonl | tail -14 | cut -c1-420; done
