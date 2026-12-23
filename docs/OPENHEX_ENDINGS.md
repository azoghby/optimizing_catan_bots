# How four-player games ended

**Test a route to ten before committing to the fourth city.** Compare the resources and roads needed for the next legal site, a road takeover and a development purchase against the remaining deck. A city that wins immediately takes priority.

## The road race

Across [100 cached games](OPENHEX_COMPETITION.md#sample), 65 winners finished with Longest Road, 46 with Largest Army and 23 with both. On the winning turn, 26 claimed Road and nine claimed Army. Of those 26 Road claims, 20 took the award directly from another player, a four-point swing between them. Fourteen involved a bank exchange and two used a free road.

| Roads placed on winning turn | 0 | 1 | 2 | 3 | 4 |
| --- | ---: | ---: | ---: | ---: | ---: |
| All wins | 57 | 23 | 14 | 5 | 1 |
| Claimed Road that turn | 0 | 10 | 11 | 4 | 1 |
| Took Road from another seat | 0 | 7 | 8 | 4 | 1 |

In [one example](https://openhex.io/games/61e3236db60b424e), Red began at seven visible points, made four bank exchanges and placed four roads to win. Overall, 29 winners started the winning turn at six visible points or fewer. Test threats using reachable paths, ports and plausible spending power. Counting one new road per turn misses 16 of the 26 finishing claims.

## Late spending

Count each purchase made from seven or more **visible** points immediately before the action. Free roads, exchanges and played cards are excluded. All four seats are included. The 100 winners and 300 other seats contributed 84 and 92 qualifying buyers respectively.

| Purchases | Development | Paid roads | Settlements | Cities | Development share |
| --- | ---: | ---: | ---: | ---: | ---: |
| Winners | 75 | 123 | 67 | 49 | 23.9% |
| Winners before their winning turn | 70 | 74 | 25 | 18 | 37.4% |
| Other seats | 97 | 94 | 34 | 24 | 39.0% |

Removing the winning turn shrinks the development share gap from 15.1 to 1.6 percentage points. These action counts offer little support for a general late-game penalty on drawing cards. They do not measure which alternatives were affordable.

## Expert's last 11 ranked games through 04:32 UTC on December 23

In ten losses, nine winners held Road, four claimed it on their last turn and Expert lost the award at some point in four games. Expert reached seven visible points in only one loss. The sample spans revisions and overlaps the competition sample by three games. It gives little evidence about Expert's late purchase mix.

- In [the latest loss](https://openhex.io/games/449bc8e38fdd4d5a), Expert upgraded twice on turn 76 to reach eight visible points. All 25 development cards were gone. The nearest settlement needed three more roads, and the remaining rolls paid Expert eight ore and nothing else. Expert made no purchase on turns 80, 84 or 88. Blue won on 90.
- In [Expert's win](https://openhex.io/games/5d11e0d29c1b4ecd), the fourth city also left eight visible points, with the next settlement two roads away. Expert built one road on turn 61, then used three bank deals and four more paid roads to take Road on 65.

Only seven of the 400 competition seats built four cities. Six did so on their winning turn. The [seventh](https://openhex.io/games/ad8e95d5e29e407d) never got another turn. This is too little evidence to call four cities a trap.

## Reproduce

Use the [fixed competition cache](OPENHEX_COMPETITION.md#reproduce) and completed [Expert](https://openhex.io/bots/d56fa91c3e5d4678) public replay JSON files in `.local/openhex/`. The command reads local files only. It uses turn boundaries including pre-roll moves, public buildings and award transfers. The site calculation finds the shortest legal extension on the current board, ignoring financing and future interference. Removing every private draw and theft identity left all 111 input reports unchanged.

```sh
.venv/bin/python -m evaluations.goal_endings --through 2026-12-23T04:32:32+00:00
```
