#!/bin/sh
# Run from any directory. Use a fresh seed block after changing the candidate.
set -eu
cd "$(dirname "$0")/.."
export PYTHONHASHSEED=0
export PYTHONPATH="$PWD/.upstream/catanatron:$PWD/.local/v18/deps"
python=.venv/bin/python
start=${1:?Supply the start of an unused evaluation seed block}
case "$start" in
    *[!0-9]*|0?*) echo "Use a nonnegative integer without leading zeroes" >&2; exit 1 ;;
esac
output=".local/v18/pilot-$start.json"
if test -e "$output"; then
    echo "Already evaluated this starting seed. Choose a fresh block." >&2
    exit 1
fi
boards=${BOARDS:-96}
workers=${WORKERS:-4}
limit=${LIMIT:-48}
"$python" - "$start" "$boards" "$workers" "$limit" <<'PYCODE'
import sys
from evaluations.v18_gate import check_block
from bots.v18 import MODEL
start, boards, workers, limit = map(int, sys.argv[1:])
if min(boards, workers, limit) < 1 or limit > 8000:
    raise SystemExit("Use positive counts and a training prefix of at most 8000")
check_block(MODEL.parent, start, boards)
PYCODE
"$python" -m evaluations.v18_corpus
"$python" -m evaluations.v18_outcomes
"$python" -m evaluations.v18_rollouts --limit "$limit" --worlds "${WORLDS:-4}" --workers "$workers"
"$python" -m evaluations.v18_fit --fresh-limit "$limit"
mkdir -p ".local/v18/run-$start"
for name in model.json fit.json outcomes.json audit.json; do
    cp ".local/v18/$name" ".local/v18/run-$start/"
done
"$python" -m evaluations.v18_gate --start "$start" --boards "$boards" --workers "$workers" --output "$output"
