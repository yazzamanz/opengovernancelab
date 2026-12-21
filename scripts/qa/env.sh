# Source this. QA's paths; override any of them in the environment before sourcing.
# QA_HOME holds the venv, the two Lovdata packs, logs and the scratch worktree; nothing there is committed.
QA_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
export REPO=${REPO:-$(cd "$QA_DIR/../.." && pwd)}
export QA_HOME=${QA_HOME:-$HOME/ogl-qa}
export QPY=${QPY:-$QA_HOME/venv/bin/python}
export QPACKS=${QPACKS:-$QA_HOME/packs}
export WT=${WT:-$QA_HOME/wt}
export QA_LOGS=${QA_LOGS:-$QA_HOME/logs}
mkdir -p "$QA_LOGS"
