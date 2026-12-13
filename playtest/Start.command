#!/bin/sh
set -eu
cd "$(dirname "$0")"
export PATH="$PATH:$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin"
if [ ! -f .pilot-ready ] || [ ! -x .venv/bin/python ] || [ ! -f .upstream/ui/dist/index.html ]; then
  for tool in git uv node npm; do
    if ! command -v "$tool" >/dev/null 2>&1; then
      echo "Missing $tool. Read START HERE.txt for first-time setup."
      exit 1
    fi
  done
  echo "First launch downloads the engine and dependencies. Keep this window open."
  sh setup.sh
  touch .pilot-ready
fi
export PYTHONHASHSEED=0 PYTHONPATH="$PWD/.upstream/catanatron"
exec .venv/bin/python launch.py
