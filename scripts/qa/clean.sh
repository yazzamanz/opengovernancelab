# clean.sh: remove old QA worktrees and pytest temp folders, never those of a running chain (lesson Y22x)
S=/tmp/claude-0/s/216107000524/scratchpad; cd /home/user/opengovernancelab
busy=$(pgrep -af "chain.sh qa-pr" | grep -o "qa-pr[A-Za-z0-9]*" | sed 's/qa-pr//' | sort -u)
for d in $(ls -d $S/pt-* $S/wt* 2>/dev/null | xargs -rn1 basename); do
  skip=; for b in $busy; do case $d in wt$b|pt-$b|pt-$b-*) skip=1;; esac; done
  [ -n "$skip" ] && { echo "kept $d (chain running)"; continue; }
  git worktree remove --force "${S:?}/${d:?}" 2>/dev/null || rm -rf "${S:?}/${d:?}"; done
git worktree prune; df -h / | tail -1 | awk '{print "free: "$4}'
