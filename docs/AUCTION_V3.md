# Auction V3 results

**Auction V2.2 remains the ranked bot.** No experimental policy passed the independent selection criteria. Offline Normal and Expert are unchanged. All play in this study was local. The [research branch](https://github.com/azoghby/optimizing_catan_bots/tree/research/auction-v3) contains the experimental players, [full study](https://github.com/azoghby/optimizing_catan_bots/blob/73db562/docs/AUCTION_V3.md) and [chronological protocol](https://github.com/azoghby/optimizing_catan_bots/blob/research/auction-v3/docs/AUCTION_V3_PROGRESS.md).

The [four-player standings](https://openhex.io/leaderboard/4p) at 05:26 UTC on December 27, 2026 placed AuctionV22 at #30 with a rating of 1573.66 and six wins from 20 games. The leader, Baa Humbug 7, had 1862.51. Local results do not change that record.

## Verify the results

Run from the repository root with Python 3. No game engine, credentials or downloads are needed.

```sh
python evaluations/v3_scorecard.py
python evaluations/v3_scorecard.py --json
python -m unittest tests.test_v3_scorecard
```

The [compact archive](../evaluations/deal_data/v3_screens.json) contains 18 studies, 50 matched comparisons, **11,584 games on 3,296 assigned board seeds**. Shared control games count once. For each board, both players use the same seat against the same lineup and matched random streams. A gain means only the challenger won. A loss means only the control won. The reader checks consistency and recomputes two-sided exact paired p-values from those changes. JSON output includes results by lineup and seat. No adjustment was made for screening many candidates. The archive records outcomes, timing and action digests. It cannot authenticate individual moves or recreate private training caches. The separate 7,328 simulated continuations include 1,040 from a superseded ordering experiment. They do not count as independent boards or full matches.

## Production and trading

In 384 local control games, Auction won 104 of 189 when above the other seats’ average production by round six and 52 of 195 otherwise. Its 20 ranked games split three wins in each group of ten. Good rolls help pay for buildings, and buildings also score points. A strong correlation does not tell us which action to take.

- Across 72 public seats from five leading bots and 20 Auction games, average opening production was similar at 20.26 and 20.50 pips. A pip represents one expected card per 36 rolls before robber blocks and shortages. By turn six, the leaders averaged 29.68 versus 28.45. Cities accounted for most of the gap.
- Removing domestic trades since the preceding turn left inputs missing on 38 of 82 early production builds for leaders and 10 of 19 for Auction, holding the rest of the observed moves fixed. That is an accounting check. Players might have found other ways to fund those builds.
- In a separate sample of [ten games from the new leader](https://github.com/azoghby/optimizing_catan_bots/blob/73db562/docs/V3_FINAL_LEADER.md), two wins contributed 30 of 35 net early trade cards. The same two rivals supplied 29 of those 30. A strong trading result may depend heavily on who is at the table.

## What survived new boards?

| Local trial | Boards | V2.2 wins | Candidate wins | Gains / losses | Win-rate change, 95% interval |
|---|---:|---:|---:|---:|---:|
| Early expansion, independent selection | 256 | 109 | 108 | 4 / 5 | −0.39 pp [−2.73, +1.95] |
| Population offer prices, exploratory screen | 192 | 68 | 81 | 24 / 11 | +6.77 pp [+1.04, +12.50] |
| Same prices, independent replication | 512 | 201 | 188 | 44 / 57 | −2.54 pp [−6.25, +1.37] |
| Same prices, development-heavy opponents | 192 | 54 | 48 | 6 / 12 | −3.13 pp [−7.29, +1.04] |

Intervals resample whole boards within seat and lineup. The [analysis code](https://github.com/azoghby/optimizing_catan_bots/blob/73db562/evaluations/v3_results.py) uses 5,000 draws. The earlier positive pricing screen was one of many tests. On replication, the first changed offer closed on its original terms on 102 boards, up from nine. Both versions built a settlement or city after that quote on 53 boards before ending the turn. Early concessions often replaced later negotiations.

The selected expansion policy sometimes saved a development purchase to fund a build. Across its 21 changed positions, gross claims over the next 16 rolls rose from 212 to 217, but the robber blocked 23 cards instead of 11. One game alone reversed the income comparison. All nine changed wins on the selection grid replayed exactly. Two earlier exploratory replays differed under parallel execution before matching on a serial diagnostic. Timing remains a research limitation.

Selection failed. The reserved 1,024-board confirmation remains unused. A useful next test is whether Auction can fund early growth while retaining the cards and Knight access needed to defend concentrated production, preserve a route to an award and finish the game.
