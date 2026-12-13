#!/bin/sh
set -eu
cd "$(dirname "$0")"
export PYTHONHASHSEED=0
export PYTHONPATH="$PWD/.upstream/catanatron${PYTHONPATH:+:$PYTHONPATH}"
exec .venv/bin/python -m evaluations.eval_replay_learning "$@"
