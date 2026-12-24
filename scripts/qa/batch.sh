# batch.sh LABEL PR:HEAD7 ... : chain newest main + all PRs stacked, merge all on green
L=$1; shift; S=/tmp/claude-0/s/216107000524/scratchpad; cd /home/user/opengovernancelab
while pgrep -f "chain.sh qa-pr" >/dev/null || pgrep -f "merge_batch.sh" >/dev/null; do sleep 60; done
git fetch -q origin; m=$(git rev-parse --short=7 origin/main); c=$(git rev-parse origin/main); ok=()
for p in "$@"; do N=${p%%:*}; H=${p#*:}; git fetch -q -f origin pull/$N/head:refs/qa/pr$N
  [ "$(git rev-parse --short=7 refs/qa/pr$N)" = $H ] || { echo "$N moved, left out"; continue; }
  t=$(git merge-tree --write-tree $c refs/qa/pr$N 2>/dev/null) && c=$(git commit-tree $t -p $c -p refs/qa/pr$N -m "qa $L $N") && ok+=("$p") || echo "$N conflicts in stack, left out"; done
[ ${#ok[@]} -gt 0 ] || { echo "nothing to test"; exit 0; }
git branch -f qa-pr$L $c; echo "stack on $m: ${ok[*]}"
# a PR that adds a dependency (owner-approved) needs it in the QA venv, at the stack's own pins (lesson Y22w)
git diff --quiet origin/main $c -- pyproject.toml || { echo "pyproject.toml changes; installing the stack's dependencies"
  git show $c:pyproject.toml | $S/venv/bin/python -c "import sys,tomllib;print('\n'.join(tomllib.load(sys.stdin.buffer)['project']['dependencies']))" > $S/deps$L.txt && $S/venv/bin/pip install -q -r $S/deps$L.txt 2>&1 | grep -v notice; }
QPACKS=$S/packs22 QA_HOME=$S WT=$S/wt$L bash scripts/qa/chain.sh qa-pr$L > $S/logs/$L.out 2>&1
X=$(grep "DONE $L" $S/logs/chain.log | tail -1); echo "$X" | cut -c1-200; grep -E "^FAILED" $S/logs/q$L-full.log | head -8
echo "$X" | grep -qE "full: [0-9]+ passed" && echo "$X" | grep -qE "conn: [0-9]+ passed" && echo "$X" | grep -q "docs-lint: ok" && ! echo "$X" | grep -qiE "failed|error" || { echo "chain not clean, no merge"; exit 0; }
[ "$(df --output=avail -k / | tail -1)" -gt 3000000 ] || { echo "disk low, no merge"; exit 0; }
args=(); for p in "${ok[@]}"; do N=${p%%:*}; H=${p#*:}; s=$(gh api repos/yazzamanz/opengovernancelab/pulls/$N --jq .head.sha); case "$s" in $H*) ;; *) echo "head $N moved, no merge"; exit 0;; esac
  until r=$(gh api repos/yazzamanz/opengovernancelab/commits/$s/check-runs --jq '[.check_runs[]|select(.name=="pytest")|(.conclusion//.status)]|join(",")'); case "$r" in *progress*|*queued*) false;; *) true;; esac; do sleep 60; done
  echo "pytest $N $r"; [ -n "$r" ] && [ -z "$(echo "$r" | tr , "\n" | grep -vx success)" ] || { echo "pytest $N not green ($r), no merge"; exit 0; }
  [ "$(gh api repos/yazzamanz/opengovernancelab/pulls/$N --jq .head.sha | cut -c1-7)" = $H ] || { echo "head $N moved, no merge"; exit 0; }
  args+=("$N:$H:$S/qa/merge$N.md"); done
git fetch -q origin; [ "$(git rev-parse --short=7 origin/main)" = $m ] || { echo "main moved, no merge"; exit 0; }
# The chain writes the tested commit as git abbreviates it, which may be longer than 8 (LESSONS 24 Dec); take it from the line.
t=$(echo "$X" | awk '{print $3}'); case "$c" in $t*) ;; *) echo "chain line names $t, not the stack $c; no merge"; exit 0;; esac
QA_HOME=$S timeout 2400 bash scripts/qa/merge_batch.sh $L $t "${args[@]}" 2>&1 | tail -12
