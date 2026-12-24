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
