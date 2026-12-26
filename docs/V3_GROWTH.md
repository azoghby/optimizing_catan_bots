# Development purchases when nearby land runs out

**Research candidate** `evaluations.goal_v3growth.Candidate` inherits Auction V2.2. It tests a single decision at a would-be turn end. On 38 of 200 old stress boards, at least one such decision qualified. This is exposure only. The candidate still needs independent paired games.

## Why isolate this decision?

The previous [growth reserve](V2_GROWTH.md) delayed purchases while waiting for early upgrades. It won 99 games versus Auction's 103 on the 384-board R22 screen, with nine gains and thirteen losses. The [Army engine](V2_ENGINE.md) changed purchase order, Knight timing and negotiation together. It gained 67 wins and lost 61, raised development purchases from 5.28 to 6.47, and cut net trading income from 4.11 cards to 3.05. Neither established a winning advantage. See [R22 results](AUCTION_V2_PROGRESS.md#2142-utc--r22-outcomes-and-r23).

The 200 older Sites stress traces contained 224 own turn ends at six or fewer actual points where the deck was open and a development purchase could be funded. In 153 cases, the nearest city, settlement or linked road and settlement was at least two cards away or unavailable. Another 71 were one card away. The same archive had 732 direct development purchases in this score range. This experiment targets the unspent hands and leaves those purchases, builds and negotiations alone.

## Decision

1. Start only when V2.2 wants to end a standard four-player turn at six or fewer actual points. Skip after another development purchase this turn. Require a legal draw or a single legal bank exchange to fund it. Preserve any immediately affordable city, settlement or connected road plus settlement.
2. Estimate the points reachable from existing homes, direct expansion sites and sites one paid road from the current network. Count the largest mutually compatible subset respecting distance and remaining road pieces. Add one point per site and one per possible upgrade, up to four cities. Existing awards and private points already count in our own score. If this route can reach ten, keep V2.2's decision. The estimate is conditional on holding awards and access. Longer roads, future awards and blocking by rivals can change it.
3. Compare waiting with paying for the card now. Compute the probability of reaching our next turn without a forced discard and with a funded city, settlement or linked expansion. Use four fair rolls in order, accounting for simultaneous claims, public bank stock, existing ports and the current robber. Only the first available project matters in each outcome. The forecast holds buildings fixed and omits trades, theft, future card effects and rival spending.
4. Spend if the reduction in that probability is smaller than the estimated chance of a hidden VP. The draw prior uses only our own cards, public plays and the standard deck composition. Other development effects get no additional credit. This comparison is a heuristic. Delaying a high-production city may cost more than the one point used here. The 40 ms cooperative deadline keeps the incumbent on incomplete calculations.

The bank payment is a separate legal action. The policy decides again at the next prompt. It imposes no persistent commitment on the seat.

## Historical checks

Use the patched local environment and the original stress cache, seeds 96230000–96230199.

```sh
python -m unittest tests.test_v3growth tests.test_v3plan
PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 python -m evaluations.goal_v3growth_audit --survey
```

The audit identified 59 conditional interventions across 38 boards. One was a direct draw and 58 were bank payments. The estimated territorial ceilings were four points once, six points eight times, seven points four times, eight points 26 times and nine points 20 times. The full observer history reproduced each reduced-prefix recommendation. With full public memory and search disabled, V2.2 ended the turn on all 59 prompts, and all 58 bank payments led to an immediate draw in a one-action probe. The audit never draws the card or reads the subsequent outcome to choose an action. Later qualifying turns in a game still use the original trajectory.

One local run measured 0.011 / 11.10 / 16.03 / 36.94 ms at p50 / p95 / p99 / maximum for the added rule on historical turn ends with at least three cards. Measurements excluded prefix reconstruction, legal action generation and baseline search. The diagnostic uses an unlimited clock. Local contention can exceed the candidate's deadline.

- Seed 96230019, turn 32. Trading four sheep for ore reduces forecast building readiness by about 0.0022. The estimated VP draw probability is 0.1765. The short-route ceiling is six.
- Seed 96230017, turn 14. Trading four wheat for sheep reduces building readiness by 0.2080 against a 0.2273 VP prior. This narrow decision at a four-point ceiling is a useful stress case for delayed growth costs.
- The curated [White roll 18 position](https://openhex.io/games/ba7e80c2324c4ed7) from the Army engine tests selects a four-sheep bank exchange for wheat and then a direct development draw when given a turn-end alternative. Separate tests cover an open route to ten, occupied land, adjacent targets, road supply, bank and draw legality, current-turn purchases, alternative building funding, timeout fallback, hidden-card reassignment and deck order.

These probes do not estimate win rate. Check the first actual change per board on matched seeds, including all unchanged games in the denominator. Track city timing, settlement count, net trade income, bank cost and development purchases before concluding that additional draws helped.
