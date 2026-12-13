#!/bin/sh
set -eu
cd "$(dirname "$0")"
revision=ecf931181b9a65bb4116a2153fb78c16f1438e00
if [ ! -d .upstream ]; then
  git clone https://github.com/bcollazo/catanatron.git .upstream
  git -C .upstream checkout --detach "$revision"
fi
test "$(git -C .upstream rev-parse HEAD)" = "$revision"
# Unlayer the layout changes before validating the patches they extend.
if git -C .upstream apply --reverse --check ../patches/tile-background.patch 2>/dev/null; then
  git -C .upstream apply --reverse ../patches/tile-background.patch
fi
if git -C .upstream apply --reverse --check ../patches/controller-ui.patch 2>/dev/null; then
  git -C .upstream apply --reverse ../patches/controller-ui.patch
fi
if git -C .upstream apply --reverse --check ../patches/score-panel.patch 2>/dev/null; then
  git -C .upstream apply --reverse ../patches/score-panel.patch
fi
if git -C .upstream apply --reverse --check ../patches/clean-panel.patch 2>/dev/null; then
  git -C .upstream apply --reverse ../patches/clean-panel.patch
fi
for patch in catanatron.patch board.patch trades.patch practice.patch counter-engine.patch counter-ui.patch versions-ui.patch draft-default.patch robber-choice.patch clean-panel.patch score-panel.patch controller-ui.patch practice-tests.patch offline-fonts.patch tile-background.patch; do
  if [ "$patch" = versions-ui.patch ] && git -C .upstream apply --reverse --check ../patches/draft-default.patch 2>/dev/null; then
    continue
  fi
  if { [ "$patch" = catanatron.patch ] || [ "$patch" = trades.patch ]; } && git -C .upstream apply --reverse --check ../patches/counter-ui.patch 2>/dev/null; then
    continue
  fi
  if [ "$patch" = board.patch ] && git -C .upstream apply --reverse --check ../patches/practice.patch 2>/dev/null; then
    continue
  fi
  if [ "$patch" = catanatron.patch ] && git -C .upstream apply --reverse --check ../patches/trades.patch 2>/dev/null; then
    continue
  fi
  if ! git -C .upstream apply --reverse --check "../patches/$patch" 2>/dev/null; then
    git -C .upstream apply "../patches/$patch"
  fi
done
cp ui/* .upstream/ui/src/pages/
uv venv --allow-existing --python 3.12 .venv
uv pip install -e '.upstream[web]' numpy
(cd .upstream/ui && npm ci && npm run build)
