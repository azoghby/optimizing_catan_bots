# Comparing scoring routes after a purchase

The [experimental policy](../bots/route_candidate.py) starts from v_17's decision and reconsiders paid builds at four through seven actual points. It preserves trades, special prompts and late finishes. For each competing first purchase it projects the public board and the remaining hand. It compares combinations of upgrades, settlements, one or two roads for an award, Knights and hidden point draws that could close the remaining gap. It replans on each decision. No projection requires reading a rival's cards or the order of the deck.

The score combines estimated rolls to fund the remaining purchases, the current risk of a rival finishing first and a penalty for relying on uncertain draws or contested sites. The 3-unit switching margin is experimental. The model holds projected production fixed after the first move, considers at most two follow-up sites, and approximates rival interference. It uses the unseen development pool as a draw prior and does not model future opponent purchases. Its score is not a calibrated win probability.

## Results

The first changed decision on each of 60 new v_17 boards yielded 11 comparisons. Eight switched from a road to a settlement, two from a development card to a city, and one from a road to a city. In 88 paired futures the original actions won 19 and the alternatives won 25. These positions are a small diagnostic sample. On board 951000 move 293, Red held one each of wood, brick, sheep and wheat. The new choice was to secure a settlement first, preserving the option of two future cities and a road award.

Across 360 separate mixed-table boards, the challenger won 101 games, v_17 won 97, and v_16 won 99. Against v_17 it gained five wins and lost one. Its paired gain of 1.11 percentage points had a 95% board interval from 0.00 to +2.50. Against v_16 the gain was 0.56 points with an interval from −2.78 to +3.89. All 1,080 games finished. The 95th percentile for 37,983 candidate decisions was at most 6.7 ms. The lower bounds did not clear both release thresholds. Browser and local practice retain v_17.

## Reproduce

```sh
export PYTHONPATH=.upstream/catanatron PYTHONHASHSEED=0
.venv/bin/python -m evaluations.eval_routes
.venv/bin/python -m evaluations.eval_midgame_gate --candidate 7ed2b73 --module route_candidate --references v_16 v_17 --start 952000
```
