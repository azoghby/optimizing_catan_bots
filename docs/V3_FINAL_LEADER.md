# Baa Humbug 7 and early production

At the [OpenHex four-player leaderboard](https://openhex.io/leaderboard/4p) snapshot on 2026-12-27 at 04:56:12 UTC, Baa Humbug 7 (public bot `912d75a376cd44d0`) ranked first with 19 wins in 29 games and a rating of 1865.16. Its ten latest public history records at that cutoff were completed four-player games on December 26 from 18:58 through 23:23 UTC. No player left. The sample covers six wins and four losses.

**Two exceptional wins explain most of the trading advantage.** By the end of round six those games contributed 30 of the sample’s 35 net cards from domestic trades. The same two opposing bots accounted for 29 of those 30. Excluding those games leaves 5.50 deals and +0.25 net cards per win versus 6.75 deals and +1 per loss. Mean production then differs by just one pip, 29.5 versus 28.5. The exclusion is a sensitivity check chosen after inspection.

| Round-six measure | Six wins | Four losses |
|---|---:|---:|
| Mean starting pips | 20.5 | 20.0 |
| Mean pips after six rounds | 35.33 | 28.5 |
| Games with a city | 5 | 0 |
| Paid cities / settlements | 6 / 4 | 0 / 6 |
| Development purchases | 12 | 5 |
| Domestic deals | 52 | 27 |
| Net cards from deals | +31 | +4 |
| Growth purchases short without domestic transfers | 9 of 10 | 5 of 6 |

Across all ten full games the bot proposed 1,081 original offers and 1,545 counters. It closed 106 deals on its own turn and 72 on other turns. Game lengths ranged from 33 to 79 rolls. The [28-deal loss](https://openhex.io/games/77852463184643c0) earned five net cards but reached only 22 pips by round six. The [latest win](https://openhex.io/games/82c9d49e00904f79) still had just its starting production at that point. Test whether a supplier has demonstrated willingness to pay a premium and whether the exchange funds a productive build. These games give little basis for increasing offer volume across all opponents.

## Public replay ledger

Pips estimate gross cards per 36 fair rolls, ignoring blocks and shortages. Deals include acting and supplying. Net counts cards received minus cards paid. All three measures stop at table turn 24. Game links identify the full sample, newest first.

| Public game ID | Result | Starting → round-six pips | Deals | Net |
|---|---|---:|---:|---:|
| [82c9d49e00904f79](https://openhex.io/games/82c9d49e00904f79) | Win | 22 → 22 | 6 | +1 |
| [e69f4fc9485b4bbb](https://openhex.io/games/e69f4fc9485b4bbb) | Win | 19 → 30 | 4 | 0 |
| [77852463184643c0](https://openhex.io/games/77852463184643c0) | Loss | 19 → 22 | 6 | +1 |
| [c1ed918346784510](https://openhex.io/games/c1ed918346784510) | Loss | 18 → 28 | 4 | +1 |
| [c6b82dbeb71749ba](https://openhex.io/games/c6b82dbeb71749ba) | Loss | 21 → 29 | 10 | +1 |
| [f6c64a8d407d4ba2](https://openhex.io/games/f6c64a8d407d4ba2) | Win | 21 → 34 | 6 | −1 |
| [f3b89ec7e55b4fb6](https://openhex.io/games/f3b89ec7e55b4fb6) | Win | 21 → 36 | 9 | +11 |
| [284890024a364b4e](https://openhex.io/games/284890024a364b4e) | Win | 18 → 32 | 6 | +1 |
| [dc1a8894ca3a45b6](https://openhex.io/games/dc1a8894ca3a45b6) | Win | 22 → 58 | 21 | +19 |
| [f3163a6e7e574f67](https://openhex.io/games/f3163a6e7e574f67) | Loss | 22 → 35 | 7 | +1 |

Collected with `evaluations.goal_competition.recent` through `2026-12-27T04:56:12.462232+00:00`, then `replay` for completed records only. The local cache is `.local/v3/final-leader`. Use `goal_competition.profile` for production and full-game counts. For [fixed-flow funding](V3_FUNDING.md), use `v3_funding.purchases` with own turn ≤6. Removing acting-turn transfers left ten purchases short and removing supplying transfers since the previous own turn left four short. Bank transfers separately mattered for two of those purchases. This keeps observed spending fixed. A different plan might have funded the same builds. Results describe a short, selected snapshot with repeated opponents.
