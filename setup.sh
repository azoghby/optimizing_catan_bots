#!/bin/sh
set -eu
cd "$(dirname "$0")"
revision=ecf931181b9a65bb4116a2153fb78c16f1438e00
if [ ! -d .upstream ]; then
  git clone https://github.com/bcollazo/catanatron.git .upstream
  git -C .upstream checkout --detach "$revision"
fi
test "$(git -C .upstream rev-parse HEAD)" = "$revision"
if ! git -C .upstream apply --reverse --check ../catanatron.patch 2>/dev/null; then
  git -C .upstream apply ../catanatron.patch
fi
uv venv --allow-existing --python 3.12 .venv
uv pip install -e '.upstream[web]' numpy
(cd .upstream/ui && npm ci && npm run build)
