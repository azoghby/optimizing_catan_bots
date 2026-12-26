# One supplier substitution

**Keep experimental.** One recorded decision changed in the first 32 completed trade256 boards through table turn 48, across 1,513 recorded off-turn rejections. The reference engine validated that counteroffer. This small exposure does not justify a full-game screen by itself.

## Why test this?

In the 20 archived public V2.2 games, Auction initiated negotiations on 316 of 329 completed nonterminal turns. It made no paid purchase on 133 of those 316 turns (42.1%). The five [comparison leaders](V3_SHIFT.md) made no purchase on 305 of 784 negotiating turns (38.9%). Among V2.2’s 133 no-purchase turns, 113 had at least one proposal that would have newly funded a purchase and 89 could have funded a non-road purchase. These checks used the acting seat's own resource history and public builds, ports, bank and piece counts. They measure affordability conditional on someone taking the price.

As supplier, V2.2 countered in 82 of 559 opposing turns with bids, including 18 with a one-for-one counter. Leaders did so in 664 and 435 of 2,327 corresponding turns. Actual closure was similar, 84/559 vs 320/2,327. The leader result is concentrated in a few styles. In 34 of V2.2's opposing turns an unaffordable request had an alternate one-for-one resource that could fund another major purchase without losing an existing one. This retrospective opportunity count ignores the bidder’s incentives, safety, replay scheduling and counter budget. It is a different sample and denominator from the dry run below.

## Opt-in rule

`evaluations.goal_v3swap.Candidate` first takes V2.2's decision unchanged, including its finish checks. Only an off-turn rejection can change. The original must offer one card for one or two cards the supplier cannot pay in full. Retain the offered card and pay one different resource absent from the request. A substitution must newly fund a development card, legal settlement or city using public bank and port access while preserving every previously funded project of those three kinds. A standalone road does not qualify.

The original counter allowance, favorable supplier utility, estimated partner gain, city-funding protection and finish-risk gates still apply. Posterior hands must be consistent with the offered payment. Missing or stale evidence defaults to the rejection. One earlier counter by this supplier on the turn disables substitution even if the original has been canceled. A repeated active price is also excluded. The rule creates no additional original bids. It does not override an acceptance, a counter, a confirmation or an on-turn decision.

## Recorded prefix check

Run `PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 nice -n 15 python -m evaluations.goal_v3swap` in the research environment. This reads only the completed trade256 comparison and replays recorded Auction V2.2 control actions from seeds 131006000–131006031 through the earlier of table turn 48 and the last nonterminal turn. The same filtered history and seat view are available to both decision makers. Count at most the first changed reply per turn. An altered reply must reproduce the original with unmodified V2.2, address the correct original trade and pass the OpenHex reference validator. No proposed counter is executed.

At seed 131006022, zero-based step 475, turn 32, the supplier countered offer 114 with one sheep for one wheat. One of 32 boards was exposed. This establishes legality and reach only. We have no observed response to the changed price and no win estimate.

Run `python -m unittest discover -s tests -p test_v3swap.py` for synthetic payment orientation, readiness, risk, stale evidence, repeated replies and cache compatibility checks.
