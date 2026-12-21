#!/bin/bash
# merge_one.sh PR SHORT_HEAD REVIEWFILE : comment review + merge commit via REST, only if suites clean on that head and head unmoved.
. "$(dirname "$0")/env.sh"; R=repos/yazzamanz/opengovernancelab
n=$1; want=$2; review=$3
line=$(grep "^DONE $n $want " $QA_LOGS/chain.log | tail -1) || { echo "no suite result for $n at $want"; exit 1; }
echo "$line" | grep -q "full: [0-9]* passed in" && echo "$line" | grep -q "conn: [0-9]* passed in" && echo "$line" | grep -q "lint: docs-lint: ok" || { echo "suites not clean: $line"; exit 1; }
echo "$line" | grep -qE "failed|error" && { echo "suites not clean: $line"; exit 1; }
full=$(gh api $R/pulls/$n --jq .head.sha); [ "${full:0:7}" = "$want" ] || { echo "head moved: $full"; exit 1; }
gh api -X POST $R/pulls/$n/reviews -f commit_id=$full -f event=COMMENT -F body=@$review --jq .html_url || exit 1
gh api -X PUT $R/pulls/$n/merge -f sha=$full -f merge_method=merge --jq '.sha+" "+.message'
git -C $REPO fetch -q origin main; echo "main $(git -C $REPO rev-parse --short origin/main)"
echo "compare main tree with the tested tree yourself if the head did not contain main"
