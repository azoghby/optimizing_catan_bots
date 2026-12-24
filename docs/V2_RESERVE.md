# Auction V2 Reserve

[Reserve](../evaluations/goal_v2reserve.py) is an independent experiment on top of [Sites](../evaluations/goal_v2sites.py). In the [R24 disagreement review](V2_DISAGREEMENT.md), Core gained 46 more net cards from player trades in eight losses and discarded 45 more cards. Reserve asks whether preserving a purchase now is sometimes better than seeking another favorable exchange.

## How it decides

**How long must the cards sit in hand?** After a pass, the next normal spending window follows four rolls, including the player's next roll. During another seat's turn the horizon is one to three rolls, depending on seating. Reserve groups production by dice number, doubles city income and excludes the blocked hex. On each non-seven the forecast adds that number's payout. A seven above seven cards costs half the hand rounded down and ends the forecast. A harmless seven leaves the hand exposed to later rolls. The model assumes fair dice, fixed production and sufficient bank supply. It ignores subsequent trades, steals, board changes and second discards.

**Could Monopoly punish a concentrated hand?** Reserve counts the hidden development cards that other seats could play before the next spend. It excludes fresh purchases and cards that an active player can no longer play this turn. A without-replacement estimate uses the original supply minus public plays and the hero's own cards. The risk score adds half the estimated probability that at least one eligible card is Monopoly times the size of the largest resource stack above one. This is a heuristic charge. Opponents can hold a Monopoly, spend it elsewhere or choose a different card.

**What can the hand pay for?** Reserve checks the full price of a city, accessible settlement or development purchase using existing pieces, ports and bank stock. The purchase priorities are 1.55, 1.40 and 0.84 respectively, less 0.12 per net card lost importing inputs. It does not score speculative draws or a road that might unlock a future site. The [funding helper](../bots/turn_search.py) reserves every ingredient before returning a first exchange. Actual purchases and imports must be legal actions. The next decision starts from the updated board.

- On its turn, Reserve can replace a pass or a proposal after the first two distinct bids when exposure reaches 0.75 and a full purchase is available. It replaces a bid only if the proposed exchange would reduce the best funded purchase score by more than 0.20. An affordable import starts the sequence. With all ingredients in hand it chooses the highest-production legal location or buys a development card.
- On another player's turn, Reserve reviews Sites' intended acceptance or counter when risk after the exchange is at least 0.55 and has not decreased. It values extra cards at 0.55 each, adds 1.25 times the change in purchase score and subtracts additional exposure. Below −0.15 it declines. A larger hand that completes a city can still be worth holding.

Both checks require at least six cards or a stack of four in the hand being evaluated. This experiment leaves setup, card plays, confirmations, current building decisions and positions at eight or more actual points to Sites. None of the changes alter the offline bot or ranked default.

## Historical check

I evaluated the discard component alone on the 32 cached R24 diagnostic replays. For each completed four-roll window following the hero's turn end, I reconstructed that seat's hand from its filtered receipts and payments. I recorded the current building locations and robber before forecasting. The first actual discard in the next four rolls was counted afterward. Incomplete windows were excluded.

| Forecast at pass | Windows | Predicted cards discarded | Observed cards discarded |
| --- | ---: | ---: | ---: |
| At least 0.75 | 68 | 92.1 | 105 |
| Below 0.75 | 407 | 50.2 | 80 |
| Total | 475 | 142.3 | 185 |

The high-risk group contained 57% of discarded cards in 14% of windows. The model underestimated losses, especially in the lower group. These related observations come from games selected for changed winners. They informed development and cannot validate generalization.

## Local checks

In eight fresh matched pairs, the same two boards were wins in both arms. The policies each played through 552 table turns. Discards fell by 23 cards and net proceeds from player trades fell by 11. The smoke test showed no reduction in cards lost to Monopoly.

| Eight-game total | Sites | Reserve |
| --- | ---: | ---: |
| Cards discarded | 39 | 16 |
| Cards taken by opposing Monopoly plays | 15 | 16 |
| Net cards from player trades | +53 | +42 |
| Deals on own turn | 109 | 95 |
| Deals on other turns | 33 | 33 |
| Original proposals | 1,099 | 1,096 |
| Cities built | 3 | 4 |

The override changed 12 decisions. Five later bids and five passes became bank or port exchanges. Two bids became development purchases. No off-turn reply changed in these games. Three pairs had identical action counts with no intervention. Across 2,686 Reserve decisions, the largest per-game p95 inside the override was 0.062 ms. The maximum was 3.82 ms. These measurements exclude the inherited policy.

The [ten targeted tests](../tests/test_v2reserve.py) include a refused counter, a larger hand that funds a city, hidden development identity substitution, a blocked payout, bank stock exhaustion, price protection and a confirmed winning road. The combined 37 tests below passed. To reproduce the smoke games, use the [research environment](OPENHEX_RESULTS.md#reproduce-and-resume). The standard arena records outcomes and market counts. The card-loss measurements used the same filtered events provided to `hexbridge.local.activity` after each game. Sum `resourcesDiscarded.resources` for the hero and `monopolyPlayed.collected[hero]` for other players.

```sh
python -m unittest tests.test_v2reserve tests.test_v2win tests.test_v2margin tests.test_v2bargain tests.test_v2land tests.test_v2integration
python -m evaluations.goal_arena v2sites v2reserve --games 8 --workers 1 --seed 97330200 --out .local/reserve-smoke --matched
```

Keep Reserve experimental. A larger paired trial should separate spending at the end of a turn from rejecting risky off-turn terms. Track whether the funded purchase actually completes after a port exchange, along with sales, discard costs, Monopoly losses and wins.
