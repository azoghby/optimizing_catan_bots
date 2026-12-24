# Buyer-aware premium asks

This experiment changes the order of ordinary offers from [frozen Auction V2](AUCTION_V2.md). It lives in [goal_rmarket.py](../evaluations/goal_rmarket.py) and has no offline or ranked registration.

## Hypothesis

Auction V2 can spend much of its turn asking for pairs no individual seat wants to supply. A premium customer might have asked for exactly our card, recently offered part of the requested payment, or accepted a premium from another player. Can we find a profitable exchange earlier without cutting our price?

The seller checks each candidate one-for-two ask within 0.32 utility of the existing top offer. It compares each rival’s possible hands, current purchase options and public score. It gives the most weight to a buyer who benefits after paying both cards and has recently expressed reciprocal interest. The price adjustment is bounded by the relative surplus used at confirmation. A potential competing seller with inventory and matching interests reduces our advantage. A buyer able to exchange exactly the two requested cards at a dedicated port gets no priority when the bank can fill the order.

Only observed replies to original one-for-two quotes inform the buyer’s premium propensity. The first reply per seat and original counts, including a linked counter as a response. Missing replies are censored. A refusal can indicate missing inventory, so individual adjustments are deliberately bounded. Interest clears on a buyer’s next roll or completed exchange. The seller uses no account names, exact hidden cards or cross-game identity.

Auction V2 keeps the same bid limit, finish search, Monopoly tactics, late-game risk checks and closing policy. At eight actual points or above, with stale memory, or without a usable posterior, ordinary bids keep Auction V2’s ordering.

## Evidence used to design the test

Across 103 cached historical OpenHex records, 12,018 seat exposures to one-for-two original offers produced 112 acceptances and 59 direct exchanges. After at least four prior responses in the same game, seats with a previous premium acceptance accepted 62 of 2,999 exposures. Other seats accepted 35 of 8,159. Each original exposes three seats, including seats that cannot afford it. The sample is concentrated among a few opponents and the observations are correlated. This association motivates a weak behavioral adjustment.

I reconstructed the frozen player’s own ordinary offers from seat-filtered [V2 stress traces](../evaluations/v2stress.py). I retained decisions where the original menu’s highest score reproduced the actual bid and counted each feasible supplier separately. Feasibility requires the entire pair in at least one posterior hand. Positive gain means the rival’s estimated build utility improves by more than 0.01 after the exchange. Reciprocal interest requires a recent request for our resource and a recent offer of at least one resource we request. Execution counts only direct completions with that supplier. Accepted counters can also produce valuable deals.

| Discovery games 96230000–96230099 | Direct exchanges | Feasible supplier opportunities |
|---|---:|---:|
| Neither signal | 77 | 9,252 |
| Reciprocal interest only | 139 | 2,949 |
| Positive gain only | 108 | 600 |
| Both signals | 118 | 334 |

These are observations conditional on Auction V2’s prices. The replay cannot establish what an opponent would have done in response to another offer.


## Held-out decision replay

The same analysis on games 96230100–96230199 found the same ordering. Across both sets the reconstructed menu matched 25,309 of 25,407 original offers. The excluded cases include special bids made outside ordinary price ranking.

| Held-out signals | Direct exchanges | Feasible supplier opportunities | Share |
|---|---:|---:|---:|
| Neither | 101 | 9,712 | 1.0% |
| Reciprocal interest only | 113 | 2,883 | 3.9% |
| Positive gain only | 125 | 668 | 18.7% |
| Both | 98 | 356 | 27.5% |

I also replayed the first menu of each uninterrupted run of bids ending in a deal. The new seller put the eventual successful one-for-two price first in 157 of 437 direct premium deals, up from 115. It also displaced the first bid of 94 direct nonpremium deals and 62 bids that elicited successful counters. First-choice changes can forego valuable opportunities, so an increase in premium hits alone cannot justify promotion. The ordering pass added 0.65 ms on average across 1,208 selected menus, with p95 of 1.51 ms and a maximum of 18.82 ms on this machine. These timings omit state projection and the base decision.

## Matched pilot

Keep this seller experimental. The buyer signals predicted direct premium acceptances, but winning strength did not improve reliably. Even against the transfer field, where the candidate accumulated 1.75 more net cards per game, it won fewer games.

| Field | Pairs | Frozen Sites wins | Buyer-aware wins |
|---|---:|---:|---:|
| Normal | 60 | 21 | 28 |
| Mixed | 60 | 18 | 19 |
| Auction, Skeptic and Dealer | 60 | 26 | 20 |
| Total | 180 | 65 | 67 |

The candidate converted 23 losses and surrendered 21 wins. The paired change was +1.11 percentage points. A 5,000-resample paired board bootstrap gave a 95% interval of −6.11 to +8.33 points and the two-sided exact paired test gave p = .880. Net transfers rose from +6.63 to +7.82 cards per game, paired change +1.19 with an approximate 95% interval of +0.63 to +1.75. Original offers averaged 131.66 and 131.86. Own-turn deals rose from 12.04 to 12.46 while other-turn deals fell from 4.88 to 4.54. Development purchases averaged 5.06 and 4.94. The candidate's slowest observed decision took 447 ms.

The pilot reuses the first 120 R29 controls and first 60 R27 controls. Before each field, I replayed the first control and matched its winner, turn and action counts, market totals, hero moves and search counts. The candidate source SHA-256 starts with `6f334501fc61`. These are development boards. An independent generalization claim would require fresh boards.

Run in the [Auction V2 environment](AUCTION_V2.md) from the repository root to regenerate both arms.

```sh
python -m unittest tests.test_rmarket
python -m evaluations.goal_arena v2sites rmarket --seed 3210000 --games 120 --field vary --matched --workers 1 --out .local/ladder/repeat-market-vary
python -m evaluations.goal_arena v2sites rmarket --seed 3010000 --games 60 --field transfer --matched --workers 1 --out .local/ladder/repeat-market-transfer
```
