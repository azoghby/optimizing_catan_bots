# Premium resistance

[Reserve](../evaluations/goal_rreserve.py) is an experimental alternative to frozen [Sites](AUCTION_V2.md). It shares the public buyer model in [Market](R_MARKET.md). Its default price order is Sites. A controlled opponent experiment and independent observations are needed because premium acceptance rates differ sharply by table.

## Decision rule

* Wait until each of the three rival seats has responded to at least 24 original one-for-two proposals. At least one rival must have accepted a one-for-one proposal. A single premium acceptance by any rival prevents the fallback for the rest of the game. Our own replies are excluded.
* Count the first reply to each original per rival. An explicit counter is a response. A timeout or cancellation without a reply supplies no evidence. Opponents sometimes reject because they lack inventory, so this measures observed trading conditions and cannot prove unwillingness.
* Keep the first three prices each turn, offers at eight or more actual points, special finishing bids, Monopoly recovery and all ordinary bids when the top price is outside the one-for-two category. A stale or missing hand posterior falls back to Sites.
* When the fallback applies, inspect only as many existing prices as there are slots left. Preserve strongly supported premiums with a Market bonus above 0.10. Otherwise consider an existing one-for-one price, with no increase in the number of cards paid. With no qualifying price the original caller may still build, exchange at a port or end the turn.
* Keep confirmation logic, negotiation limits, offline play and the ranked default unchanged.

## Why test this

In the first two completed live games, the bot posted 209 one-for-two bids. No opponent accepted those original terms. Two bids elicited counters that executed, so a blanket refusal to ask for a premium would have missed useful negotiating opportunities. All 118 premium bids after the third price on turns that met the table condition went without a direct deal or a completed counter. The two games informed the design and cannot establish that the filter generalizes.

In the cached 103-game competition sample, 631 late premium asks met the same response condition. Five closed directly and two led to successful counters. In 200 seat-filtered local stress games, 215 late premium asks met it and 13 closed directly with three successful counters. These counts precede the tactical, price and posterior protections. They describe past outcomes of posted terms. Skipping a price can change an entire subsequent turn.

## Controlled field

The test rotates the hero across four seats. A deterministic shuffle assigns Normal, Dealer and the wheat-premium trader to the remaining seats. The only intervention on these three policies is to turn a direct one-for-two acceptance into a rejection. Their counteroffers remain available. Both arms see identical initial boards and independent matched dice, theft and deck streams. This is a synthetic test of a particular table condition, not a prediction of leaderboard win rate.

Run [the tests](../tests/test_rreserve.py) with `python -m unittest tests.test_rmarket tests.test_rreserve` in the [Auction environment](AUCTION_V2.md). The following code generates the paired field from the repository root.

```python
from random import Random
from catanatron.models.enums import ActionType as T
from bots.practice import Normal
from evaluations.goal_rreserve import Candidate, Sites
from evaluations.hexbridge.local import run
from evaluations.v2field import Dealer, Skeptic


class NoPremium:
    def decide(self, game, actions):
        move = super().decide(game, actions)
        if move.action_type == T.ACCEPT_TRADE:
            if sum(move.value[:5]) == 1 and sum(move.value[5:10]) == 2:
                return next(a for a in actions if a.action_type == T.REJECT_TRADE)
        return move


class Fixed(NoPremium, Normal):
    pass


class Bargain(NoPremium, Dealer):
    pass


class Scarce(NoPremium, Skeptic):
    pass


for i in range(48):
    seed, seat = 90270000 + i, i % 4
    rivals = [Fixed, Bargain, Scarce]
    Random(f"hard:{seed}").shuffle(rivals)
    rivals.insert(seat, None)
    for policy in (Sites, Candidate):
        result = run(seed, "expert", seat, hero_policy=policy, rival_policy=tuple(rivals),
                     matched=True, action_limit=6000)
        print(seed, policy.LABEL, result["winner"] == result["hero"],
              result["market"][result["hero"]])
```

## Replay checks

I reconstructed original-price menus from completed games using only the observer’s own hand and development cards, public events, bank totals, rival hand sizes and masked thefts. The reconstruction addresses ordinary pricing only. It ignores unrelated timing and turn-search state. Applying a different price to a replay cannot determine how anyone would have responded.

* Across discovery games `48fa4adb44cb4c4c` and `1146ff3a3114422a`, the ordinary top quote matched all 282 original bids. The fallback would have left 10 of the 118 gated prices intact and suggested 14 other premiums, 26 parity prices and 68 stops at the observed prompts. These are separate decisions evaluated on the original trajectories. They cannot be added up as saved actions.
* In the next two games, `7f327bb4b00c4b2d` and `843189652a1348ca`, 248 of 249 ordinary top prices matched. The single difference occurred before a Monopoly play, outside this experiment’s ordinary price logic. There were four direct deals and three successful counters from 187 premium asks. No turn met the resistance condition.
* All 631 late gated offers in the historical sample came from HexN. On 60 additional pre-run games disjoint from that sample and our archived games, 200 came from theoryv2 and 27 from hexlab-evo-v1. Six of 227 gated offers closed directly (2.64%), versus 30 of 1,807 ungated late offers (1.66%). Prior refusal alone did not predict worse conversion in the new field.
* Applying the high-score and buyer-support exceptions individually to the 227 recorded opponent prices retained 31, including three of the six direct deals. Three more deals came from the remaining 196. This checks the usefulness of the exceptions on other agents’ posted terms. They use different menus and strategies.

## Self-play checks

In the first 48 pairs of the controlled field above, Reserve won 14 games to Sites’ 11. Nine losses became wins and six wins became losses. The paired 95% bootstrap interval spanned −8.33 to +22.92 percentage points. The exact paired p-value was .607. Reserve reduced original offers from 121.17 to 81.63 per game. Own-turn deals dropped from 9.56 to 8.83, net cards from +3.02 to +2.56 and development purchases from 5.31 to 4.83. The throughput gain therefore had measurable opportunity costs.

The 200 archived [stress games](../evaluations/v2stress.py) covered five opponent fields and rotated seats. I checked all 215 eligible historical prices against fresh Sites and Reserve actors. The Sites controls matched. The fallback would have altered 200 of those historical choices, including seven direct deals and three successful counters. Twenty-four games contained a possible divergence. I reran those 24 from the beginning with matched streams. Keeping the 176 unaffected controls fixed, Reserve won 76 games to Sites’ 77, losing two previous wins and gaining one. Total proposals including counters fell from 26,264 to 26,087. These are development games with reused controls, so the small change is descriptive.

## Independent no-premium field

Repeat the controlled loop with `range(1000, 1144)` for 144 disjoint pairs, seeds 90271000–90271143. Reserve won 52 games to Sites’ 48, gaining 19 and losing 15. The paired change was +2.78 percentage points, with a 95% paired bootstrap interval of −4.86 to +10.42 points and exact two-sided p = .608. A board was one resampling unit, with 5,000 draws of the complete paired sample and random seed 441.

| Metric per game | Sites | Reserve |
|---|---:|---:|
| Original proposals | 126.47 | 88.10 |
| Own-turn deals | 9.47 | 8.63 |
| Other-turn deals | 4.68 | 4.84 |
| Net cards from player trades | +2.71 | +2.53 |
| Development purchases | 5.15 | 5.16 |

The reduction in traffic replicated. The increase in wins remained uncertain. In [R32](RANKED_V2_PROGRESS.md), a different resistant field allowed one opponent to accept a sufficiently favorable premium and produced 62 wins against 67. Keep this fallback experimental.
