# When an upgrade is available

**The old stress games show little delay once a city is affordable.** Among 200 historical Sites games, 150 reached a normal own-turn decision with a settlement, a remaining city piece and the full price in hand. Sites built a city the same turn in 147. A more promising question is *which* settlement to upgrade.

## Trades and purchase timing

The [audit](../evaluations/goal_v3yield.py) replays the acting seat's filtered ledger, checking the hand against the archived view at every ordinary own-turn decision. It counts the first post-roll opportunity without outstanding trades or forced actions. No bank sale is needed at that prompt. Of 150 such positions, 136 immediately upgraded, 11 proposed a trade, two bought development and one built a road. One city followed three own turns later, one at least five turns later and one was never observed.

- The first time both an upgrade and a draw were legal, 66 of 83 seats immediately upgraded and 78 built a city that turn. Six bought development first. Three of those six built a city or settlement later that same turn.
- Across the entire archive there were 20 draws with an immediately payable city, on 16 boards. The frozen V2.2 player with public memory and search disabled chose the same draw in all 20. Four bought a city that turn and two on the next own turn. Only two decisions met [V3path's safety conditions](V3_PATH.md). Of these, only seed 96230127 turn 44 had five or more active pips convertible through a matching 2:1 port. The existing path challenger already selected a city there. The recorded game delayed the next production build seven own turns and the city 14. The ten-pip site would have paid four marginal gross cards in the first 16 rolls. This observation does not justify another draw override.

A trade qualifies when the observer could not pay two wheat and three ore before execution, could pay immediately afterward, and had upgradeable pieces. Check through the end of that player's current or next available turn. A final recorded city or turn end can close a window when the archive's action count confirms the final move missing from the event deltas. Trades are observations, not distinct games or necessarily different builds.

| Source | Funded | City by cutoff | Miss | Censored |
| --- | ---: | ---: | ---: | ---: |
| Bank | 126 | 118 | 8 | 0 |
| Other player | 77 | 72 | 4 | 1 |

Among the 12 misses, the first observed competing event was a draw ten times, a sale of wheat or ore once and a Monopoly once. These events describe purchase order. They do not show that a draw caused a loss, or that protecting every funded city would help.

## Overlap with earlier proposals

Reconstruct the [draft alternative](V3_OPEN.md) at both actual picks, then test the [first and second draw pauses](V3_EXPAND.md) on their original paths. These are separate probes. Neither a changed draft nor a changed purchase was fed into later decisions.

| Before adding a city or settlement | Eligible positions | Actual growth by next own turn | Within four own turns |
| --- | ---: | ---: | ---: |
| First draw, would pause | 26 | 7 | 17 |
| First draw, would keep | 92 | 11 | 57 |
| Second draw, would pause | 4 | 0 | 3 |
| Second draw, would keep | 54 | 7 | 29 |

The opening change affected five boards, two overlapping a first-draw pause and none a second. In each keep group one game ended without a later observed growth build. Pauses tend to pick first draws that already had relatively fast development of their economy. A timing comparison on the unchanged trajectory cannot tell us whether a pause helps.

## Site selection

For the first available city decision, compare the recorded upgrade to a legal alternative selected **before** the next roll. Rank by sum of unblocked pips with node ID as a stable tie break. One pip is one expected card per 36 rolls with the robber fixed. The label counts one extra card per matching unblocked tile over the following 16 table rolls, equivalent to four own turns. It includes the historical robber moves and excludes bank shortages. Label data never enters the selection. This is marginal gross production from upgrading an existing settlement. If a later upgrade would cover both sites, the static comparison may overstate the difference.

Of 136 immediate first upgrades, 106 had 16 subsequent observed rolls. The recorded sites contributed 390 marginal gross cards versus 434 at the highest active pip sites. Giving matching 2:1 pips a one-third bonus instead of choosing solely by active pips changed just two targets among the 115 first opportunities with full windows. Those changes paid five marginal gross cards under either rule.

| Minimum pip advantage over recorded choice | Complete changed windows | Recorded marginal cards | Alternative marginal cards |
| --- | ---: | ---: | ---: |
| Including ties | 37 | 131 | 175 |
| One | 33 | 116 | 157 |
| Two | 22 | 74 | 117 |
| Three | 17 | 57 | 91 |

A second diagnostic starts with the hand remaining after paying for the first city. Hold all buildings fixed except that one upgrade, add 16 rolls of production, and independently check affordability of another city, a road plus settlement and two draws. Apply integer bank lots at the actual port prices. Assume unlimited stock, no trades, discards, theft, intervening expenses or site competition. These are resource baskets, not executable plans. At a two-pip cutoff the recorded sites could fund those baskets in 17, 17 and 16 windows, versus 19, 18 and 17 with the alternative. Some higher-income sites hurt specific baskets. On seed 96230186 the alternative cost access to a city and two development cards despite equal gross production. The observed difference is an exploratory screen using overlapping thresholds.

## Isolated challenger

[evaluations.goal_v3yield_site.Candidate](../evaluations/goal_v3yield_site.py) inherits V2.2. It only redirects an existing first-city purchase on a standard four-player turn at five or fewer actual points. It takes the highest active pip settlement only if it gains at least two pips without losing any total matching 2:1 pips, and only from the supplied legal actions. It never delays a draw, changes a deal or touches the later proof window.

Of the 28 immediate first upgrades with at least a two-pip improvement available, the frozen policy with public memory and search disabled reproduced all 28 choices. The protected challenger redirected 19. None overlapped the five opening edits and three overlapped the earlier pause flags. This counts only upgrades made immediately at the first eligible prompt. A later first city after intervening trades may also qualify.

Sixteen of the 19 redirects had full labels. They paid 89 marginal cards versus 49 recorded, with 12 increases, three ties and one decrease. City, expansion and two-draw basket counts were 13/12/12 versus 11/11/11. On the unchanged trajectories, nine of those 16 seats built another city or settlement within four own turns, five later and two had no subsequent observed growth. The same archived positions suggested and screened the rule. The sample is too small to estimate generalization. A changed site could attract the robber, reduce resource diversity or weaken access to a critical input. Keep this isolated until compared on new boards with responding opponents.

## Reproduce

Use the [patched local environment](OPENHEX.md) and [Sites stress traces](V2_STRESS.md), seeds 96230000–96230199. The audit uses one process and no future simulations.

```sh
python -m unittest tests.test_v3yield tests.test_v3expand
PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m evaluations.goal_v3yield
```
