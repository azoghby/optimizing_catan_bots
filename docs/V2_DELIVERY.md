# Local Sites adapter

[LocalV2Seat](../evaluations/v2delivery.py) combines four opt-in corrections for replay and local reference games. It is separate from frozen Sites, the network client and offline play. It takes a coordinate-format board, a filtered seat view and that player's event history.

```python
from evaluations.v2delivery import LocalV2Seat

seat = LocalV2Seat(board, cached=True, limit=None)
move = seat.decide(view, hero, events, allow_offers=True)
```

Keep one instance per game and seat, and feed it sequential snapshots. With `cached=False` (the default), every observation rebuilds evidence. With `cached=True` the [incremental observer](V2_MEMORY.md) checks the prefix and copies evidence to a fresh actor before each decision. It still recomputes the posterior and passes the full current event history to the counter check.

## Decision order

1. A departed seat sends no move. On the active seat, take a [verified immediate award win](V2_DEPARTURES.md) before considering an open trade. The reference engine closes all standing prices when the active player moves.
2. During active confirmation, use the [full menu](V2_MENU.md) for multiple or detached originals, multiple prices from one supplier, departed seats or a short clock. Each executable action retains its actual trade ID. A single original with distinct respondents keeps the usual Sites action order.
3. For responses and ordinary play, use the standard adapter with Sites plus [Unique](../evaluations/goal_v2unique.py). If it would resend its own explicitly rejected counter price in the same turn, reject the outstanding offer instead. Earlier automatic closures do not count as refusals.
4. The optional `limit` sets the actor's original bid cap. `None` preserves the policy default. Zero or `allow_offers=False` disables new bids and lets the short-clock menu still confirm a profitable price or clear the menu with a regular action. A one-prompt override cannot carry over to the next actor. The adapter reads the caller's permission flag and does not implement a clock.

## Equivalence and differences

A single local worker compared frozen Sites, the combined adapter and its cached version at each hero prompt. All three received the same filtered view and event stream. Only one response advanced the engine. Four disjoint seeds per field rotated the tested seat. The transfer group had one Auction, one Dealer and one Skeptic in seeded order.

| Field | Seeds | Game actions | Hero prompts | Full menus | Off-turn replies | Counteroffers |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Normal | 95317000–95317003 | 3,052 | 1,022 | 170 | 89 | 11 |
| Transfer | 95317004–95317007 | 6,615 | 1,763 | 123 | 664 | 21 |

All 2,785 outgoing actions, pending robbery targets and cumulative search statistics matched in both modes. The sample checks ordinary sequential play. The local driver serializes responses and does not induce departures or hosted deadlines. These counts give no estimate of any improvement in win rate.

Separate pinned-engine tests intentionally exercise decisions that can differ from Sites. They check a rejected counter under overlapping originals, an earlier profitable price from a supplier who both accepted and countered, clearing detached prices under time pressure, and taking a winning road while an offer remains open. Tests cover both cache settings and actual engine acceptance of the selected actions. Existing limitations of each individual component still apply, including incomplete planning after departures and wall-clock variability.

## Reproduction

Use the project's local reference engine environment. The full-game sample replaces the seat constructor only for the duration of a one-process local run.

```sh
python -m unittest tests.test_v2delivery tests.test_v2menu tests.test_v2unique tests.test_v2departures tests.test_v2memory tests.test_v2integration tests.test_v2privacy tests.test_hexbridge
python -c 'from tests.test_v2delivery import sample; sample()'
```
