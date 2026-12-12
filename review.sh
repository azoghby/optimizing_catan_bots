#!/bin/sh
set -eu
cd "$(dirname "$0")"
export PYTHONPATH="$PWD/.upstream/catanatron${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONHASHSEED=0
exec .venv/bin/python -m practice.review "$@"
