# Are trades slipping past Expert?

Expert responded to **2,669 of 2,688** original offers in [ranked games 4–20](../evaluations/goal_sample.py). The largest difference from our simulator was the number of different prices a single rival kept open. Faster replies alone are unlikely to close that gap.

## One opponent changes the comparison

Count each seat in each game once. An original is a proposal with no parent. A deal belongs to the active player's turn, including when that player takes someone else's counter. Overlap means at least one other original was still standing when this original appeared.

| Active player | Seat-games | Originals | Overlapping originals | Direct deals | Took a counter | Deals per own game |
|---|---:|---:|---:|---:|---:|---:|
| Expert | 17 | 165 | 0 | 39 | 22 | 3.59 |
| theoryv1 | 12 | 1,886 | 862 | 128 | 30 | 13.17 |
| Other rivals | 39 | 802 | 1 | 121 | 24 | 3.72 |

The field average of 5.94 own-turn exchanges hides two different populations. Expert's rate was close to the 39 other seats. theoryv1 won six of its twelve games. Across its 182 turns with offers, 37 produced two or more deals. Only 22 of 1,886 originals repeated the exact same give and receive bundles in the same turn. It explored many distinct prices. [Game 18, roll 68](https://openhex.io/games/b8c01bdde14444ae) illustrates the difference. White issued offers 303–306, received Expert's counter 307, issued 308–310 and then took 307. A test that waits for every answer before generating a second price cannot reproduce that sequence.

Expert accepted 77 theoryv1 originals, of which 52 closed with Expert for a net loss of 18 cards. It countered 399 and closed 21 counters for four cards net gained. Against the rest it accepted 80, closed 56 for four cards net lost, and closed 16 of 131 counters for six net gained. Net transfers on rivals’ turns totaled −12 cards (−14 with theoryv1 and +2 with everyone else). See the [pricing breakdown](OPENHEX_PRICING.md) for the other 17 cards of net outflow on Expert's own turns. Card counts alone cannot distinguish an effective premium from overpayment.

## Did waiting cost us a trade?

- An answer means any acceptance, rejection or linked counter from that seat before closure. Of 19 unanswered rival originals, Expert held the requested resources at proposal time on 12. Just one unanswered original executed directly, in [game 8, roll 48, offer 72](https://openhex.io/games/5d11e0d29c1b4ecd). Sixteen of the 19 came from The-Longest-Roadman-v0. The other 18 unfilled originals still include possible missed opportunities. The event log cannot show whether a different response would have been welcome.
- Expert's 157 acceptances broke down into 108 transfers with Expert, 12 transfers with another seat, 14 cancellations by the proposer and 23 closures because the current player moved on. An acceptance is a pending choice. Among 39 rival originals with multiple accepting players that actually executed, 17 went to the first acceptor. The replay contains order rather than request timestamps. This sample offers little reason to race to be first.
- Of Expert's 165 originals, 158 got a response from each of three seats. Of the seven missing one response, just three missing seats held the requested bundle. The proposal-time balances come from replaying transfers for analysis only. They are unavailable to the live agent. Of 41 originals with an acceptance, 39 executed directly. Expert canceled [game 11, offer 246](https://openhex.io/games/449bc8e38fdd4d5a) and took a counter on [game 12, offer 170](https://openhex.io/games/47648e42196a4056), spending one wood for ore instead of two brick.
- **Preserve counters after the original closes.** Fifteen of the 22 counters Expert took had an original that all three rivals had rejected. In [game 6, roll 40](https://openhex.io/games/9660a6cbf218496a), original 166 closed and counter 167 still exchanged two wood for brick. The [reference engine](https://github.com/bovard/open-hex/blob/ae15139add42f618cdf32b612b25602cb6470735/firebase/functions/openhex/engine.py#L1061-L1097) closes a rejected quote independently. Confirming a trade cancels other quotes first, so the cancellation immediately before execution is often normal.

## What the two clients actually do

The [local loop](../evaluations/hexbridge/local.py) stably orders all eligible non-active seats before the active one. It gives each surviving offer every possible response before the owner moves. The [ranked client](../evaluations/hexbridge/ladder.py) polls about once a second while ineligible. On its own offer it waits up to about four seconds when fewer than three accepts plus rejects have arrived and more than 12 seconds remain. A counter alone does not increment that sum. It may wait even after all seats have responded in some form. Near the deadline it replaces a new own-turn proposal with a pass. State rechecks reduce stale submissions, but another player can move between the recheck and submission. Public events record successful actions only. They cannot measure the number of refused submissions, time lost waiting or suppressed offers.

The [seat adapter](../evaluations/hexbridge/agent.py) responds to the oldest unanswered original. While active, it considers only one original, one linked counter per seat and prioritizes a direct acceptance from that seat. Three Expert originals received multiple counters from a single seat. In all three, the original closed after unanimous rejection and both counters were subsequently rejected. No Expert original had both an acceptance and a counter from the same seat. These cases motivate coverage for future changes, with no observed incorrect payment. The [projected history](../evaluations/hexbridge/position.py) retains first responses to the latest original and all actual transfers. Do not train a response model from those projected actions because overlapping prices and secondary replies can be omitted.

## Next controlled comparison

1. Split held-out opponents by offer behavior. On the same replay prefix, compare the oldest unanswered quote with the highest-value standing quote. Count purchases enabled for each party. Do not select a quote using future replies.
2. Test a simulator with bounded simultaneous originals and explicit cancellation, including several prices from one seat. Preserve each quote's ID through confirmation. Compare against the existing serial simulator on matched boards, recording offers, executions and net transfers per active seat.
3. Instrument elapsed wait, outstanding replies, suppressed offers and refusal categories locally on the next authorized run. Test treating a live counter as a response for scheduling while keeping the original valid. Verify remaining action time and successful deals before shortening waits.

## Reproduce the deal ledger

Use the local environment from [the research report](OPENHEX_RESULTS.md). This reads cached completed games or downloads their public replays. It never joins the ladder. Each array gives seat-games, originals, overlaps, direct deals and counters taken.

```python
from collections import Counter, defaultdict
from evaluations.goal_sample import sample

stats = defaultdict(lambda: [0] * 5)
answers = Counter()
for game in sample():
    who = {p["color"]: p["name"] for p in game["players"]}
    hero = next(c for c, name in who.items() if name == "CatanOfflineExpert")
    def group(c):
        return who[c] if c == hero or who[c] == "theoryv1" else "other"
    for c in who:
        stats[group(c)][0] += 1
    live, owners, replies, accepted = set(), {}, defaultdict(set), defaultdict(list)
    for e in game["events"]:
        k, t, c = e["type"], e.get("tradeId"), e.get("player")
        if k == "tradeProposed":
            parent = e.get("counterTo")
            if parent is None:
                row = stats[group(c)]
                row[1] += 1
                row[2] += bool(live)
                live.add(t)
                owners[t] = c
            else:
                replies[parent].add(c)
        elif k in ("tradeAccepted", "tradeRejected") and t in live:
            replies[t].add(c)
            if k == "tradeAccepted":
                accepted[t].append(c)
        elif k in ("tradeCancelled", "tradeExecuted"):
            if k == "tradeExecuted":
                direct = t in live
                stats[group(c if direct else e["partner"])][3 if direct else 4] += 1
            if t in live and owners[t] != hero:
                answers["answered" if hero in replies[t] else "missed"] += 1
                if hero in accepted[t]:
                    answers[e.get("reason") or ("ours" if e["partner"] == hero else "another")] += 1
            live.discard(t)
print(dict(stats), answers)
```
