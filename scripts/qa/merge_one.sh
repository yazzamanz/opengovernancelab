#!/bin/bash
# merge_one.sh PR SHORT_HEAD REVIEWFILE [RUN TESTED_SHORT] : comment review + merge commit via REST, only if suites clean
# on the tested ref and the head is unmoved. RUN/TESTED_SHORT name a chain.sh run of the PR merged with main
# (e.g. "186m 38d09ad"); then the merge tree is checked against current main too.
. "$(dirname "$0")/env.sh"; R=repos/yazzamanz/opengovernancelab
n=$1; want=$2; review=$3; run=${4:-$1}; tested=${5:-$2}
line=$(grep "^DONE $run $tested " $QA_LOGS/chain.log | tail -1)
[ -n "$line" ] || { echo "no suite result for run $run at $tested"; exit 1; }
if [ "$tested" != "$want" ]; then
  git -C $REPO fetch -q origin main; git -C $REPO fetch -q origin "pull/$n/head:refs/qa/pr$n"
  [ "$(git -C $REPO rev-parse --short=7 refs/qa/pr$n)" = "$want" ] || { echo "head moved"; exit 1; }
  t_tree=$(git -C $REPO rev-parse "$tested^{tree}"); m_tree=$(git -C $REPO merge-tree --write-tree origin/main refs/qa/pr$n | head -1)
  [ "$t_tree" = "$m_tree" ] || { echo "main moved since the tested merge: tested tree $t_tree, merge with main now $m_tree. Retest, or check the difference by hand."; exit 1; }
fi
echo "$line" | grep -q "conn: [0-9]* passed in" && echo "$line" | grep -q "lint: docs-lint: ok" || { echo "suites not clean: $line"; exit 1; }
echo "$line" | grep -qE "error" && { echo "suites not clean: $line"; exit 1; }
# A failure counts as known only if it is listed in $QA_LOGS/known_failures.txt: tests that fail the same way on main
# with the same packs (today: pack drift against the pins in tests.yml). Anything else stops the merge.
unknown=$(grep -E "^FAILED" $QA_LOGS/q$run-full.log | awk '{print $2}' | grep -vxF -f <(cat $QA_LOGS/known_failures.txt 2>/dev/null; echo __none__) || true)
[ -n "$unknown" ] && { echo "failures not known from main: $unknown"; exit 1; }
full=$(gh api $R/pulls/$n --jq .head.sha); [ "${full:0:7}" = "$want" ] || { echo "head moved: $full"; exit 1; }
gh api -X POST $R/pulls/$n/reviews -f commit_id=$full -f event=COMMENT -F body=@$review --jq .html_url || exit 1
gh api -X PUT $R/pulls/$n/merge -f sha=$full -f merge_method=merge --jq '.sha+" "+.message'
git -C $REPO fetch -q origin main; echo "main $(git -C $REPO rev-parse --short origin/main)"
echo "compare main tree with the tested tree yourself if the head did not contain main"
