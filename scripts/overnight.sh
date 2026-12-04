#!/bin/zsh
# Overnight relay: wait for model downloads, then for the go flag (or a deadline),
# then run every task that passes its self-test on every model, 3 runs per language.
# Start early by creating runs/models-v0.1/GO.
set -u
cd "${0:A:h}/.."
PY=.local/venv/bin/python
OUT=$PWD/runs/models-v0.1
DEADLINE=${DEADLINE:-04:30}
log() { print -r -- "[$(date +%H:%M:%S)] $*"; }

# Models run as soon as each one is downloaded and smoke-tested (run_models.py waits per model).

deadline_epoch=$(date -j -f "%Y-%m-%d %H:%M" "$(date -v+1d +%Y-%m-%d) $DEADLINE" +%s)
[[ $(date +%H:%M) < $DEADLINE ]] && deadline_epoch=$(date -j -f "%Y-%m-%d %H:%M" "$(date +%Y-%m-%d) $DEADLINE" +%s)
until [[ -f $OUT/GO ]] || (( $(date +%s) >= deadline_epoch )); do sleep 30; done
log "starting (GO flag: $([[ -f $OUT/GO ]] && echo yes || echo deadline))"

# Freeze the code for the whole night: later edits in the working tree don't leak into later models.
SNAP=$OUT/code-snapshot
rm -rf $SNAP && mkdir -p $SNAP
cp -R mlb tasks scripts configs $SNAP/
ln -s "$PWD/.local" $SNAP/.local
ln -s "$PWD/runs" $SNAP/runs
git rev-parse HEAD > $SNAP/GIT_HEAD
git status --porcelain > $SNAP/GIT_STATUS
cd $SNAP
log "code snapshot at $SNAP (HEAD $(cat GIT_HEAD | cut -c1-7))"

$PY -m mlb selftest > $OUT/selftest-before-run.txt 2>&1
bad=$(awk '$1=="BAD"{print $2}' $OUT/selftest-before-run.txt | sort -u)
all=$($PY -c "import sys;sys.path.insert(0,'.');from tasks import TASKS;print(' '.join(sorted(TASKS)))")
good=()
for t in ${=all}; do [[ " ${bad//$'\n'/ } " == *" $t "* ]] || good+=$t; done
log "tasks passing selftest (${#good}): ${good[*]}"
log "tasks excluded: ${bad//$'\n'/ }"
$PY scripts/run_models.py run --name models-v0.1 --repeat 3 --tasks "${(j:,:)good}"
log "overnight done"
