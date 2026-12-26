# Frozen public openings

[The manifest](../evaluations/deal_data/v3_corpus.json) records the original [opening study](V3_PICK.md) in sampling order. Its 273 distinct public OpenHex game IDs comprise 100 fit games, 153 later games and 20 diagnostic games. Both evaluation groups finished strictly after the last fit game. Repeated opponents can cross groups. The later and diagnostic games have informed research and should stay outside future blind confirmation.

Each entry is a game ID and a SHA-256 digest of a canonical public projection. It includes turn order, terrain and numbers, ports, initial robber, all 16 placements in order, four grants, final winner color and winning score. Map lists and road endpoints are sorted, and JSON uses sorted keys with compact separators. Verification checks completion, seat colors, a ten-point target, no departures, agreement of winner fields, opening chronology and the fit cutoff. No player IDs, names or timestamps are stored. The outcome checks provenance only. The opening model sees no result features.

This digest does not cover later moves, trades, private observations or the complete replay. It cannot authenticate the server or independently certify that the recorded actions were legal. The separate feature digest and weight check bind the ordered training sample to the frozen opening model.

## Reproduce

After [development setup](DEVELOPMENT.md), start in the repository root. With a flat directory of public replay files named by game ID plus `.json`, the following commands run locally.

```sh
export PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 PYTHONPATH="$PWD/.upstream/catanatron"
.venv/bin/python -B -m unittest tests.test_v3_corpus
.venv/bin/python -B -m evaluations.v3_corpus --cache .local/public-openings
.venv/bin/python -B -m evaluations.v3_corpus --cache .local/public-openings --score
```

For a fresh cache, explicitly request missing public replays first. The existing [public reader](../evaluations/goal_competition.py) uses one request at a time with a delay. No account or gameplay is needed. If the service no longer provides a game, verification remains incomplete. Reuse the same directory to resume. A mismatched cached file raises an error and is never automatically replaced.

```sh
.venv/bin/python -B -m evaluations.v3_corpus --cache .local/public-openings --fetch
```

Omit `--cache` for offline verification against the original archive directories. The verifier loads only listed IDs in frozen order. It ignores later additions. The optional `--score` replays the recorded setup, refits both choice models and checks the stored training digest and rounded weights before scoring the two evaluation groups. It writes no model files.

For the original archive, the manifest was constructed by applying `evaluations.v3_corpus.manifest` to `evaluations.goal_v3reply_audit.groups()`. That grouping changes as new files arrive. Use `verified()` for the frozen sample. This audit verified the 273 cached public projections and synthetic tests offline. No downloads or model refit were run during the audit.
