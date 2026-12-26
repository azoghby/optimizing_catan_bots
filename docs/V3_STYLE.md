# Early investment choices on OpenHex

**Auction V2.2 bought a development card before its first paid settlement or city in 16 of 20 ranked games.** Five comparison bots did so in 32 of 72 seats. Leaders varied substantially. Even theoryv2 often opened with a development card. The strongest lead for testing is whether Auction can convert a diverse opening into additional production sooner.

## First investment through each player's sixth turn

These counts use the first development purchase, paid settlement or city. A separate column tracks any paid road before that investment or before the cutoff if there was no investment. Both comparison seats with no investment built a paid road. The final column counts seats that built at least one settlement or city by the end of table turn 24, including those that bought development first. Free roads and starting settlements never count. All included games followed the four-seat turn order six times through that cutoff.

| Seat | Games | Dev | City | Settlement | None | Paid road before investment | Added production |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| AuctionV22 | 20 | 16 | 3 | 1 | 0 | 5 | 13 |
| theoryv2 | 15 | 10 | 1 | 4 | 0 | 5 | 13 |
| Nimbus-A5 | 17 | 6 | 5 | 5 | 1 | 10 | 13 |
| Nimbus-A2 | 15 | 7 | 2 | 6 | 0 | 8 | 11 |
| daddy-o-1.0 | 11 | 2 | 2 | 7 | 0 | 9 | 11 |
| puffer-4p-v12s | 14 | 7 | 2 | 4 | 1 | 7 | 11 |
| Five bots pooled | 72 | 32 | 12 | 26 | 2 | 39 | 59 |

A first purchase can be followed by several more. Auction bought 37 development cards, 7 cities and 12 settlements by the cutoff. The five comparison bots bought 91, 34 and 48 respectively. Among seats that bought development first, 9/16 Auction and 21/32 leader seats added production by the cutoff. Two [Auction wins](https://openhex.io/games/fde1f6a6396647eb) [in this group](https://openhex.io/games/0cb547ce6b3b4a90) had five and three development purchases respectively with no early city or expansion. [Game 20](https://openhex.io/games/78bf3e72665f433e) also bought three with no early production build and lost. A development opening can work.

## Compare similar openings

A road pair means positive initial production of both wood and brick. A city pair means both wheat and ore. Each row reports first investments in the order dev / city / settlement / none.

| Opening | Auction | Leader seats |
| --- | ---: | ---: |
| Neither pair | 1 / 0 / 0 / 0 | 0 / 1 / 0 / 0 |
| City pair only | 6 / 3 / 0 / 0 | 13 / 7 / 1 / 1 |
| Road pair only | 3 / 0 / 0 / 0 | 4 / 1 / 10 / 0 |
| Both pairs | 6 / 0 / 1 / 0 | 15 / 3 / 15 / 1 |

Weight each leader row's proportions by Auction's corresponding number of openings. The resulting 20-seat reference is 9.21 dev, 4.68 city, 5.50 settlement and 0.61 none. The single seat in the first stratum carries a full game's weight. These are coarse comparisons, without exact matching on income or trade opportunities.

All 41 seats with both pairs started one road from their nearest available site. Auction built a city or settlement by its third turn in 0/7 and sixth in 2/7. Leaders did so in 16/34 and 30/34. Auction's mean sheep and wheat production was 1.43 and 6.86 pips versus 2.91 and 4.21. One pip represents one expected gross card per 36 rolls. Restricting to all five resources leaves only four Auction games and 25 comparison seats. By turn six, 1/4 and 23/25 had added production. This subgroup is exploratory and includes both Auction wins mentioned above.

## Forecast from the completed draft

The [local diagnostic](../evaluations/v3_style.py) fits a four-class multinomial logistic regression to older public seats. Inputs are the five resource pips and five public starting-card counts derived from second placements, minimum wood/brick, minimum of wheat and two-thirds ore, number diversity, port presence, minimum extra roads to a free site capped at four and turn index. Only the initial board, turn order and 16 public setup placements reach the feature builder. No opponent hands, private dev identities, later offers, purchases, player IDs or results enter prediction. Future events provide labels. The fit uses training-only standardization with a 0.25 scale floor, ridge coefficient 0.05 including intercept, 500 fixed gradient steps of size 0.25 and no tuning. A constant comparator uses the training class counts plus one each.

| Test seats | Model | Log loss | Multiclass Brier | Accuracy |
| --- | --- | ---: | ---: | ---: |
| Leaders | Constant | 1.1516 | 0.6518 | 44.4% |
| Leaders | Opening economy | 0.9926 | 0.5535 | 55.6% |
| Auction | Constant | 1.0479 | 0.5965 | 80.0% |
| Auction | Opening economy | 1.0829 | 0.6253 | 55.0% |

The model expected 6.76 Auction dev openings and 25.75 among leaders. Subtract each group's expected rate from its actual rate and compare Auction minus leaders. The development gap is +37.5 percentage points, with a descriptive 95% game bootstrap interval of +15.1 to +57.4. The settlement gap is −22.8 points, interval −37.6 to −7.1. Resample complete games separately within each test archive 5,000 times, keeping all focal seats in a game together and the fitted model fixed, NumPy seed 203. This omits uncertainty in fitting, repeated player families across games, selection and subgroup exploration. The constant predictor beats the fitted one on Auction. These residuals measure a mismatch with older play and cannot identify a better policy.

## Provenance and limits

Use [older public competition games](R_ELITE.md), the [recent public sample](AUCTION_V3_PROGRESS.md) and [the ranked ledger](AUCTION_V22_RANKED.md). Keep four-seat completed games to ten without departures. Training uses 152 seats from 97 games completed by December 23, 2026. The name-prefix filter excludes focal bot families from the training seats. Other seats in a game against an excluded opponent remain eligible. The six training names are Quo, The-Longest-Roadman-v0, catanrl-4p-greedy-v2, 2s-Damara-Jax, HexN and catanai-r14. The five comparison names occur in 39 of the 40 departure-free games in the 42-game recent cache, completed December 24–26 UTC. Auction's 20 games completed December 25. All focal test seats are later than training. The two test periods overlap. The code rejects train/test overlap in focal bot ID, name, game or tile layout. Nonfocal opponents may recur. The two Nimbus versions share a family. This is a retrospective convenience sample with many shared matches and no independent win-rate validation.

Run in the [pinned local environment](OPENHEX.md) with the three replay caches present. No network or full continuations are needed.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m evaluations.v3_style
python -m evaluations.v3_sameboard
python -m unittest tests.test_v3_style
```

SHA-256 of sorted included game IDs joined with line feeds and no trailing newline:

| Cache | Digest |
| --- | --- |
| .local/openhex/competition | be3a4406297692d3988c463af02e6b2d3033cc551a11581084b5dcef34fbfad7 |
| .local/v3/elite | cc26582773789fa0e722839800bcdc0413c8a159ada0eda758ae3ad2d657b011 |
| .local/ladder/live22/replays | 14975df711e60baa2a7a770a10f4125417b8191d6d54bbe52a3eee5a9776338e |

## What happened at the same tables?

The [same-board check](../evaluations/v3_sameboard.py) found one or more of the five comparison bots in 17 of Auction's 20 games. These 26 opposing seats are separate from the 72 comparison seats above. The first four purchase columns count seats. For the last two columns, average each side's indicators within a game, then weight the 17 games equally. This gives a table with three comparison bots the same weight as a table with one.

| Side | Seats | Dev | City | Settlement | None | Built by six | Dev first, game mean | Built by six, game mean |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Auction | 17 | 14 | 2 | 1 | 0 | 11 | 82.4% | 64.7% |
| Comparison bots | 26 | 4 | 6 | 15 | 1 | 25 | 11.8% | 94.1% |

The players shared a board and dice sequence. Their starting sites, ports, roll exposure before their sixth action turn, trades and robber pressure differed. Players also competed directly for sites and influenced each other's decisions. The ranked games had uneven seat rotation. Auction played first through fourth 4, 6, 8 and 2 times respectively across all 20 games. The shared-table sample reuses Auction games, so it cannot serve as independent validation.

## Why test the next purchase?

Return to the original 20 Auction games and separate 72 comparison seats. Among players who started with both resource pairs and bought development first, **five of six Auction seats bought another development card next**. The sixth built a settlement. Of 15 comparison seats, eight bought another development card, five built a settlement and two upgraded a city. By the sixth turn, 1/6 Auction seats and 12/15 comparison seats had added production. Even among the eight comparison seats that drew twice, five still built by six. The follow-up counts use the same nonroad purchases as the opening table.

These small groups were selected after observing the first investment. The gap could reflect weaker sheep income, cards already spent or how late the first purchase occurred. Auction won two of the five games in which it drew twice and had no early production gain. [Theoryv2 also won](https://openhex.io/games/ba638627b33c4ebc) after opening with development on both resource pairs and building no city or settlement by six.

**Next test.** On fresh boards, compare the first development purchase against saving for a reachable build. Separately, after an initial draw, branch at the next affordable draw before any new production build. Compare drawing again with reserving wheat and sheep for a settlement or wheat and ore for a city. Determine eligibility from the current position, including available bank exchanges. Treat proposed player trades as uncertain. Track time to first production gain, award losses and paired wins, grouping decisions from one board together. This separates the timing of the first investment from the decision to keep drawing.
