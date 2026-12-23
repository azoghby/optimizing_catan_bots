# Longest Road scoring patch

`patches/longest-road.patch` is an opt-in change for the pinned Catanatron engine at `ecf931181b9a65bb4116a2153fb78c16f1438e00`. Setup does not apply it. The [OpenHex engine](https://github.com/bovard/open-hex/blob/ae15139add42f618cdf32b612b25602cb6470735/firebase/functions/openhex/engine.py) remains authoritative for ranked games. The patch affects native play, simulated continuations and predictions of what a future road would do.

A road can start or end at an opponent's building. It cannot continue through it. When a settlement splits a route, a new leader must have at least five roads and lead outright. A tied holder keeps the award. If the old holder drops out of a tie at the top, nobody gets it. A player losing the award loses two points even when it goes unclaimed.

## Validate without changing the running engine

Run from the project root after the usual development setup. The first command checks compatibility. The tests use two temporary source files extracted from the upstream revision and load them under isolated module names.

```sh
git -C .upstream apply --check ../patches/longest-road.patch
PYTHONPATH="$PWD:$PWD/.upstream/catanatron" .venv/bin/python -B -m unittest -v tests.test_longest_road_patch
```

Six tests cover short cuts, removal, ties, transfers, a new leader after a vacancy and two blocked endpoints. The optional seventh test compares both engines with the [reference checkout](OPENHEX.md#run-a-local-check). First generate the [competition report and cached public replays](OPENHEX_COMPETITION.md#reproduce), then run the comparison offline.

```sh
PYTHONPATH="$PWD:$PWD/.upstream/catanatron:$PWD/.local/openhex/ref/firebase/functions" \
OPENHEX_ROAD_REPORT=.local/openhex-competition.json \
.venv/bin/python -B -m unittest -v tests.test_longest_road_patch
```

Across 100 games, the original engine disagreed on 151 of 4,454 positions after a road or settlement placement. The 23 affected games included 12 with an incorrect award holder at 41 positions. The patched engine matched the reference for all four lengths and the award holder in every position. Repeated positions can reflect the same earlier discrepancy. This measures scoring agreement. It does not show how many games would change winners.

## Apply separately after trials

Finish current runs first. From the project root, apply the change after setup. Restart the interpreter and use a new results directory so old and patched trials stay separate.

```sh
git -C .upstream apply --check ../patches/longest-road.patch &&
git -C .upstream apply ../patches/longest-road.patch
```

To remove only this patch, run the reverse check and application.

```sh
git -C .upstream apply --reverse --check ../patches/longest-road.patch &&
git -C .upstream apply --reverse ../patches/longest-road.patch
```
