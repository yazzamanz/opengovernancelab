#!/bin/bash
# chain.sh REF...  : three suites on each ref (qa-prN or a sha) in the scratch worktree $WT, one at a time.
. "$(dirname "$0")/env.sh"
[ -d $WT ] || git -C $REPO worktree add -q --detach $WT origin/main
cd $WT
for ref in "$@"; do
  git checkout -q --detach "$ref" || { echo "FAIL checkout $ref" >> $QA_LOGS/chain.log; continue; }
  h=$(git rev-parse --short HEAD); n=${ref#qa-pr}
  PP=$(ls -d $WT/core/ontology $WT/core/publish $WT/core/agents/law_graph_agent $WT/core/connectors/*/ | tr '\n' ':')
  PYTHONPATH=$PP NLOD_PACK=$QPACKS/gjeldende-lover.tar.bz2 NLOD_FORSKRIFT_PACK=$QPACKS/gjeldende-sentrale-forskrifter.tar.bz2 $QPY -m pytest -q -p no:cacheprovider --basetemp=$QA_HOME/pt-$n-full > $QA_LOGS/q$n-full.log 2>&1
  PYTHONPATH=$PP OGL_REQUIRE_CONFORMANCE=1 $QPY -m pytest -q -p no:cacheprovider --basetemp=$QA_HOME/pt-$n-conn core/connectors > $QA_LOGS/q$n-conn.log 2>&1
  PYTHONPATH=$PP $QPY scripts/docs_lint.py > $QA_LOGS/q$n-lint.log 2>&1
  echo "DONE $n $h full: $(tail -1 $QA_LOGS/q$n-full.log) | conn: $(tail -1 $QA_LOGS/q$n-conn.log) | lint: $(tail -1 $QA_LOGS/q$n-lint.log)" >> $QA_LOGS/chain.log
done
