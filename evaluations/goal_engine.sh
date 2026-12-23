#!/bin/sh
# Build an isolated reference runtime, leaving any active baseline untouched.
set -eu
cd "$(dirname "$0")/.."
out=.local/ladder/engine
mkdir -p "$out/catanatron"
if [ ! -d "$out/catanatron/catanatron" ]; then
  cp -R .upstream/catanatron/catanatron "$out/catanatron/"
fi
if ! git apply --reverse --check --directory="$out" patches/longest-road.patch 2>/dev/null; then
  git apply --directory="$out" patches/longest-road.patch
fi
git apply --reverse --check --directory="$out" patches/longest-road.patch
