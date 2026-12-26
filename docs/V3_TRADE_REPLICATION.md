# Rival purchase veto on fresh boards

**Keep V2.2 as the baseline.** V3trade reduced rivals' near-term spending again. It did not reproduce the screening win gain. A narrower test of vetoing incoming acceptances deserves priority over extending the veto to more prices. It needs new boards and a direct policy comparison.

| Completed run | V2.2 wins | Trade wins | Hero gains / losses | Difference in percentage points, paired 95% interval | Exact p |
|---|---:|---:|---:|---:|---:|
| [Panel1 screen](V3_INTERACTION.md) | 49/128 | 60/128 | 15 / 4 | +8.59 [+2.34, +14.84] | .019 |
| Replication | 107/256 | 105/256 | 9 / 11 | −0.78 [−4.30, +2.34] | .824 |

The screen selected among seven challengers. Keep the two estimates separate. Both used cached observations with the same four fields and four seats, eight and sixteen boards per field-seat cell respectively. Screen seeds start at 131003000 on revision `6f09e2fc`. Replication seeds start at 131006000 on `32f0c359`. The revision and source digests differ. The Trade module, V2.2 alias and Rwealth source files are unchanged between those revisions. Replication p99 hero latency was 84.82 ms for V2.2 and 83.44 ms for Trade. Neither arm reported any over-budget move or search fallback.

## Every first disagreement

Each board enters one row based on its first changed choice. Gains and losses refer to eventual hero wins with either policy continuing throughout. A material change remains after stripping unexecuted offers and replies and comparing executed deals by parties and goods. All first changes came from the hero.

| First V2.2 choice → Trade choice | Screen boards | Material | Gains / losses | Replication boards | Material | Gains / losses |
|---|---:|---:|---:|---:|---:|---:|
| Accept → reject | 27 | 22 | 8 / 2 | 53 | 37 | 5 / 2 |
| Counter → reject | 18 | 10 | 2 / 1 | 23 | 17 | 1 / 3 |
| Confirm → cancel | 20 | 20 | 5 / 1 | 45 | 45 | 3 / 6 |
| No change | 63 | 0 | 0 / 0 | 135 | 0 | 0 / 0 |
| Total | 128 | 52 | 15 / 4 | 256 | 99 | 9 / 11 |

In replication, 22 of 121 first disagreements changed only negotiation messages by this measure. Of 53 would-be acceptances, 30 led to the original or linked order closing with us. Alternate suppliers on that order rose from 13 to 20. For the 23 would-be counters, 13 closed with us and alternate fills stayed at five. All 45 confirmations would have executed. Canceling an already agreed deal removes a concrete option.

| Lineup | Screen gains / losses per 32 | Replication first changes per 64 | Replication gains / losses per 64 |
|---|---:|---:|---:|
| Normal | 2 / 0 | 34 | 1 / 5 |
| Mixed | 6 / 2 | 36 | 3 / 2 |
| Resistant | 4 / 0 | 19 | 2 / 2 |
| Novel | 3 / 2 | 32 | 3 / 2 |

Normal accounts for four net losses. Mixed and Novel each gained one. The screen's strong Resistant result disappeared. These small, exploratory splits cannot justify switching by opponent lineup.

## Lost opportunities and substitution

Follow each party separately from the prompt through the end of that party's current or next turn, stopping at game end. Count a road, development draw, settlement or city as a paid purchase. Growth counts a settlement or city. The denominators below include terminal games that stopped before an off-turn player could act. Replication reached the hero's turn in 118 → 119 cases and the rival's in 119 → 119.

| Conditional on first disagreement | Screen, 65 boards, V2.2 → Trade | Replication, 121 boards, V2.2 → Trade |
|---|---:|---:|
| Hero bought anything | 47 → 44 | 71 → 66 |
| Hero grew | 14 → 19 | 25 → 26 |
| Rival bought anything | 39 → 33 | 85 → 68 |
| Rival grew | 14 → 8 | 41 → 30 |
| Rival acquired full proposed receipt elsewhere before first purchase | 11 → 17 | 21 → 39 |
| Rival eventually won | 20 → 14 | 36 → 36 |

Alternative supply sums gross imports from other players and maritime trades before the first paid purchase. It excludes receipts from the focal partner, production and theft. Neither replacement nor a matching purchase proves that a particular card was needed. In replication 22 rivals purchased only in V2.2 and five only in Trade. The rival eventually won equally often in both arms. Reducing immediate purchases did not reliably identify a winning trade decision.

**The 11 lost wins have no single visible cause.** Ten involved an original deal that executed with us, versus eight of nine gains. Ten would have returned more cards than we paid, versus seven gains and 94 of 121 changed boards overall. Eight returned at least two of one resource versus four gains and 61 of 121 changes. A repeated wood or brick return appeared in six losses and one gain across 29 disagreements, compared with one loss and one gain across 13 such screen disagreements. Those prices are worth inspecting for road flexibility and port value. These were retrospective slices.

- On nine losses and five gains the hero's ordered list of paid purchase types stayed identical. Locations, draws and remaining stock can still differ. Only one loss had a purchase in V2.2 and none in Trade. One showed the reverse. The vetoed rival won seven losses. A third party won the other four.
- On seed 131006017, turn 66, V2.2 sold wheat for two brick and built a road. Trade canceled and made no paid purchase. The rival acquired wheat elsewhere after the cancellation and built a city in both arms. This is a plausible missed opportunity. On seed 131006147, the reverse happened. Trade bought a development card where V2.2 bought nothing, yet lost.
- On seed 131006162 the hero built two cities in both arms. The rival only built an immediate road in the V2.2 arm, yet a third player won in Trade. On gain 131006200 the hero gave up an immediate road and still won. The first changed action alone cannot explain later outcomes.

No price rule was fitted here. A future ablation should compare incoming acceptance checks alone against V2.2 and full Trade on untouched matched boards, retaining legal proof wins. The first-choice subsets above cannot estimate that ablation because later interventions can differ.

## Reproduce

Use the pinned ladder environment and both completed directories. The reader verifies the public board, timing, action and trade ledgers, completed reports and shared control provenance where applicable. It does not replay policies or reconstruct hidden hands. Add `--cases` for every board, including unchanged ones.

```sh
python -m evaluations.v3_trade_replication
python -m unittest tests.test_v3_trade_replication
```
