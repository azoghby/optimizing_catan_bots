# Opening patience without assumed trades

[evaluations.goal_v3patient.Candidate](../evaluations/goal_v3patient.py) is an isolated Auction V2.2 experiment. It can replace a direct first development draw with a legal end turn once per game. It does not add bids, change bank decisions, redirect builds or modify the [original expansion challenger](V3_EXPAND.md).

## Why limit the pause?

Seventeen of 26 first-draw holds in the previous stress audit depended on credit for a trade that another seat might refuse. This challenger removes that credit completely. It retains the four-roll shared-production forecast, discard risk, current bank stock, integer port lots, site races and unblocked production. A hold requires a saving score of at least 2.0 adjusted pips and a margin of at least 1.8 over drawing. Those are inherited research thresholds, not estimated win rates.

Require two setup settlements, exactly one own roll, zero previous own draws and no own turn end in the action prefix. Ending the turn closes the window permanently. A later paid road cannot reopen it, even if the player instance is recreated. A missing setup prefix fails closed. The inherited checks also reject a pass with a funded production project, a playable card or a hand of seven or more. Only accept a legal end-turn result. Other recommendations and incomplete evaluations revert to the original draw. The 40 ms extra clock is cooperative.

A public threat also vetoes the pause. Keep the incumbent if any rival holds either award, has a road length of four or more, has played at least two Knights, or has visible points plus facedown card count of at least four. This last test deliberately counts every unknown card as a possible point. For example, three visible points and one card trigger the veto regardless of its face. This conservative opening bound does not estimate the probability that the card is a point. The policy uses neither rivals' actual totals nor their card identities.

## Archived decisions

These are probes of filtered original decisions before the first city or settlement. Use the [Sites stress archive](V2_STRESS.md), seeds 96230000–96230199, and [Auction V2.2's 20 public games](AUCTION_V22_RANKED.md). The frozen policy with reconstructed public memory and search disabled reproduced the original draw in every changed case.

| Archive | Boards | First draws before growth | On opening turn | Zero credit before extra guards | Confirmed pauses |
| --- | ---: | ---: | ---: | ---: | ---: |
| Sites | 200 | 118 | 86 | 9 | 9 |
| Auction V2.2 | 20 | 16 | 10 | 2 | 1 |

The ranked change was [game 8](https://openhex.io/games/a55f3528e64c4237). Its saving score was 2.574 versus 0.538 after a draw. The later opportunity in game 20 was excluded. The threat guard did not remove any otherwise qualifying hold in these small samples. Unit tests independently cover both awards, road and Army proximity, hidden-card reassignment, private-score invariance, the first-turn limit and expiry.

The stress probe took 5.01 / 13.74 / 17.69 / 22.90 ms at p50, p95, p99 and maximum, excluding reconstruction and baseline search, with the extra clock disabled. No continuation or live game was played. Historical exposure cannot establish whether the pause gains wins.

Use the [patched local environment](OPENHEX.md) with both replay archives.

```sh
python -m unittest tests.test_v3patient tests.test_v3expand
PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m evaluations.goal_v3patient
```
