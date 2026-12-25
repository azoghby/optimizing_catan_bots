# Auction V2.2 · city funding

**Use V2.2 for a limited four-player benchmark.** It won 290 of 640 fresh local games against V2.1’s 272. The largest gain came against one specific opponent mix. V2.2 has no ranked results in this study. V2.1 remains available, and offline play is unchanged.

## What the bot does differently

The [frozen release](../evaluations/goal_auctionv22.py) selects the existing Rwealth policy. It checks for a V2.1 immediate finish first. When pricing or answering a trade, it estimates how likely the hand is to afford a city after four rolls, both before and after trading. The [forecast](../evaluations/goal_rfund.py) accounts for resources arriving together on the same number, ports, the robber and limited bank stock. It can preserve wheat or ore for a city, while still accepting deals that unlock other purchases or offer enough extra cards. The veto stops at seven actual points.

One limitation is that future spending, discards and robber movements are held fixed. After a departure, the projection can count claims from a departed player's buildings even though the server excludes those claims. An audit of 68 pre-departure states across 34 ranked games matched all 1,496 one-roll checks at actual and reduced bank supplies. Changing hidden opposing resource identities and point totals left 800 tested funding decisions unchanged.

## Evidence

All four panels use matched random streams, fresh boards and rotating seats at [b2d1759](https://github.com/azoghby/optimizing_catan_bots/commit/b2d17599001c5301130f9c6c40bb4bff4af657e0). Resistant players limit direct acceptance of unfavorable prices. Transfer mixes an older Auction, a wheat-focused Normal and a dealer. These are familiar local opponents.

| Panel | Candidate | Boards | V2.1 wins | Candidate wins | Gained / lost | Exact paired p |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| R41 Resistant | Funding and calibrated search | 256 | 111 | 122 | 16 / 5 | .0266 |
| R42 Transfer | Funding and calibrated search | 256 | 105 | 105 | 11 / 11 | 1.0000 |
| R43 Resistant | Funding only | 384 | 165 | 169 | 12 / 8 | .5034 |
| R44 Transfer | Funding only | 256 | 107 | 121 | 16 / 2 | .0013 |

The combined model gained 2.15 percentage points across its two fields, paired bootstrap 95% interval −0.20 to +4.69, p=.1263. Keep it experimental. The [decision audit](R_COMBINED_AUDIT.md) found that the funding rule explained the first divergence in all seven changed outcomes of the preceding R38 pilot. Testing those opening differences across 56 new continuations tied 25–25.

Pooling R43 and R44 as a secondary analysis gives **+2.81 percentage points** for the funding rule alone, interval +0.94 to +4.69, p=.0051. The net gains by seat were 8, 4, 3 and 3. Fourteen of the 18 came from Transfer. The earlier R36 Normal/Mixed test gained eight net wins in 1,024 pairs (p=.382). There is no direct head-to-head comparison of the two variants on the same fresh boards, and individual p values do not adjust for the full research campaign.

All 81 outcome changes in the [paired ledger](auction_v22_pairs.csv) reproduced in separate games with the same winner, duration in turns, move counts, market aggregates and hero search summary. No replay showed a partial recorded search by any seat or an action at least 1.25 seconds long. Original logs capture hero searches only. This checks summary agreement, not every action. On R43–44 median game p95 rose from 43.45 to 43.73 ms. The slowest V2.2 decision was 598 ms.

## Losses and next steps

Across ten lost pairs V2.2 bought the same total number of development cards, built 20 fewer roads and placed six fewer settlements. On seed 5010139 it gained 11 net cards in trades versus four but placed one road versus six. These are outcome-conditioned differences. In the earlier audit, a concrete failure on seed 4710156 was declining a deal that could pay for a road and settlement together. Test legal connected builds before vetoing a sale for city funding. Avoid general penalties on development cards.

[Two additional V2.1 games](auction_v21_followup.csv) ended in wins against the same three hexlab opponents. See the [research log](RANKED_V2_PROGRESS.md) for the lucky double victory point draw and the two distinct winning Monopoly choices. This left the existing account at 20/58, #40 at 1494.14 immediately after game 34. Benchmark V2.2 separately against a broader field. Track lineups and compare departures, completed trades, blocked production and opportunities to expand.

## Reproduction

Use the [patched research environment](OPENHEX.md#ranked-auction-v21) without starting a public game. Activate the virtual environment and keep the hash seed at zero. Use fresh output directories. Run the following in order.

```sh
run_panel() {
  python -m evaluations.goal_arena rproof "$1" --matched --seed "$2" --games "$3" --field "$4" --workers 4 --out ".local/ladder/$5"
  python -m evaluations.v2report "$5" "$2" "$3" "$4" rproof "$1"
}
run_panel rcombined 4710000 256 resistant verify41
run_panel rcombined 4810000 256 transfer verify42
run_panel rwealth 4910000 384 resistant verify43
run_panel rwealth 5010000 256 transfer verify44
python -m evaluations.r_recheck --workers 4 --panel verify41 4710000 256 resistant --panel verify42 4810000 256 transfer
python -m evaluations.r_recheck --workers 4 --candidate rwealth --panel verify43 4910000 384 resistant --panel verify44 5010000 256 transfer
```
