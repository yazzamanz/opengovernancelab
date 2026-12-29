#!/bin/bash
# merge_batch.sh RUN TESTED_SHORT PR:SHORT_HEAD:REVIEWFILE ...
#
# Merges several PRs, tested together as one tree, in the order given, with as few production deploys as possible.
# Every merge commit but the last carries "[skip netlify]", so Netlify builds main once. With DEPLOY=0 the last one
# carries it too (nothing deploys; a later merge brings the batch live).
#
# Before anything is posted it checks: the suites are clean on run RUN at TESTED_SHORT (chain.sh), with no failure
# outside known_failures.txt; every head is unmoved; merging the heads onto main as it is now, in this order, gives the
# tested tree exactly. After the merges it checks that main's tree is the tested tree.
. "$(dirname "$0")/env.sh"; R=repos/yazzamanz/opengovernancelab
run=$1; tested=$2; shift 2
line=$(grep "^DONE $run $tested " $QA_LOGS/chain.log | tail -1)
[ -n "$line" ] || { echo "no suite result for run $run at $tested"; exit 1; }
echo "$line" | grep -q "conn: [0-9]* passed in" && echo "$line" | grep -q "lint: docs-lint: ok" || { echo "suites not clean: $line"; exit 1; }
echo "$line" | grep -qE "error" && { echo "suites not clean: $line"; exit 1; }
unknown=$(grep -E "^FAILED" $QA_LOGS/q$run-full.log | awk '{print $2}' | grep -vxF -f <(cat $QA_LOGS/known_failures.txt 2>/dev/null; echo __none__) || true)
[ -n "$unknown" ] && { echo "failures not known from main: $unknown"; exit 1; }

git -C $REPO fetch -q origin main
prev=$(git -C $REPO rev-parse origin/main)
for item in "$@"; do
  IFS=: read -r n want review <<< "$item"
  [ -f "$review" ] || { echo "no review file for $n: $review"; exit 1; }
  base=$(gh api $R/pulls/$n --jq .base.ref); [ "$base" = main ] || { echo "#$n has base $base, not main: a merge would not reach main (P29h, 29 Dec)"; exit 1; }
  git -C $REPO fetch -q origin "pull/$n/head:refs/qa/pr$n"
  [ "$(git -C $REPO rev-parse --short=7 refs/qa/pr$n)" = "$want" ] || { echo "head of $n moved"; exit 1; }
  out=$(git -C $REPO merge-tree --write-tree $prev refs/qa/pr$n) || { echo "$n does not merge cleanly onto the batch so far"; exit 1; }
  prev=$(git -C $REPO commit-tree $(echo "$out" | head -1) -p $prev -p refs/qa/pr$n -m "batch check $n")
done
want_tree=$(git -C $REPO rev-parse "$tested^{tree}"); got_tree=$(git -C $REPO rev-parse "$prev^{tree}")
[ "$want_tree" = "$got_tree" ] || { echo "the batch onto main now gives tree $got_tree, not the tested $want_tree. Retest."; exit 1; }
echo "batch checked: tree $got_tree"
# GitHub's own merge can refuse what git merges cleanly (two merge bases, LESSONS 24 Dec). Ask GitHub about every PR before merging any.
for item in "$@"; do
  IFS=: read -r n want review <<< "$item"
  for try in 1 2 3 4 5 6; do st=$(gh api $R/pulls/$n --jq .mergeable_state); [ "$st" = unknown ] || break; sleep 10; done
  [ "$st" = dirty ] && { echo "GitHub calls #$n dirty (merge conflicts); nothing merged"; exit 1; }
done

i=0; last=$#
for item in "$@"; do
  i=$((i+1)); IFS=: read -r n want review <<< "$item"
  full=$(gh api $R/pulls/$n --jq .head.sha); [ "${full:0:7}" = "$want" ] || { echo "head of $n moved during the batch; stopped before it"; exit 1; }
  label=$(gh api $R/pulls/$n --jq '.head.label' | tr ':' '/')
  title="Merge pull request #$n from $label"
  if [ $i -lt $last ] || [ "${DEPLOY:-1}" = 0 ]; then title="$title [skip netlify]"; fi
  # Merge first, then say "merged": a review must never claim a merge that GitHub refused.
  # GitHub puts the PR title in the merge commit's body. A title with "[skip netlify]" then stops the publish (d09d75e, 29 Dec),
  # so the body is always given here: the PR title with the mark taken out.
  body=$(gh api $R/pulls/$n --jq .title | sed 's/ *\[skip netlify\]//g')
  gh api -X PUT $R/pulls/$n/merge -f sha=$full -f merge_method=merge -f commit_title="$title" -f commit_message="$body" --jq '.sha[0:7]+" "+.message' || { echo "GitHub refused to merge #$n; stopped, no review posted for it"; exit 1; }
  gh api -X POST $R/pulls/$n/reviews -f commit_id=$full -f event=COMMENT -F body=@$review --jq .html_url
done
git -C $REPO fetch -q origin main
main_tree=$(git -C $REPO rev-parse "origin/main^{tree}")
echo "main $(git -C $REPO rev-parse --short origin/main) tree $main_tree"
[ "$main_tree" = "$want_tree" ] && echo "main is the tested tree" || echo "WARNING: main's tree is not the tested tree"
