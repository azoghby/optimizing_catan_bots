# What did the 65 trade refusals actually deny?

All 65 first differences in the completed panel reproduced under both named policies, including 45 replies on another seat's turn. The [independent trace review](V3_TRADE_REVIEW.md) covers public exposure and panel uncertainty. Here the question is whether exchanging the quoted cards *adds an affordable project* for either side, after allowing ordinary bank and port substitutes.

**The main uncertainty is the value of saving cards.** In 27 cases the rival gained no new measured build or draw in any payment-compatible hand in our sample. Those cases include seven of the 15 gains and three of the four losses. Forcing a rival to pay a bank fee can matter. The data give little support to treating every refusal as a blocked win.

## Coverage

The completed shared-control panel compared Auction V2.2 and v3trade on seeds 131003000–131003127, revision `6f09e2fcf06c62637a886b0dac6714b582ad9d6f`, arena fingerprint `a0bd88fd43228ea8f28d727c71d00b53e971df144e4ebd06d3a4d7057c4c4b92`. There were 63 unchanged pairs. Each of the other 65 had a positive reproduced refusal margin. A gain means the hero won only in the challenger game. A loss means the reverse. Later actions can differ, so these are whole-game labels.

| V2.2 choice | Cases | Closed with hero | Gains / losses | Hero new build / draw | Rival new build / draw at ≥50% | No rival unlock | Visible 8+ / inferred risk below 8 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Confirm own offer |16|16|4 / 1|0 / 3|4 / 5|7|0 / 1|
| Confirm received counter |4|4|1 / 0|0 / 0|0 / 1|3|0 / 0|
| Accept another player's offer |27|20|8 / 2|0 / 1|5 / 7|12|1 / 4|
| Counter another player's offer |18|7|2 / 1|1 / 5|3 / 10|5|1 / 4|
| Total |65|47|15 / 4|1 / 9|12 / 23|27|2 / 9|

The hero paid one card for two on 48 quotes. Across all quotes the rival would receive 20 wheat, 16 ore, 16 sheep, 10 wood and six brick. Both of the low-support quotes (fewer than half the sampled hands could pay) were unexecuted counters, seeds 131003092 and 131003127. Original offers, returned counters and other suppliers' transactions are distinct. Only a same-turn confirmation of that exact ID with this hero and rival counts.

Among the 47 executed quotes, the hero added a build option once and a draw six times. The rival crossed the 50% threshold for a new build nine times and a draw 15 times. Twenty showed no rival unlock. Through each player's first end of turn after the confirmation, the hero built a settlement or city 11 times and drew in 19 cases. The rival grew in 11 and drew in 17. A purchase can follow intervening production, trades or card plays. Terminal games truncate the window. The 18 unexecuted quotes still account for two gains.

## What the prompt can tell us

- Evaluate before and after with [the project menu](../evaluations/goal_v3trade.py), public board and bank, hero-only hand, and the prior event prefix filtered to that seat. Build covers a city, settlement, road plus settlement or one-road award. Draw includes an army-oriented purchase. “New” means at least one new type within that category. Categories can overlap. This does not value a second identical purchase, cheaper financing, every staged bank replenishment or a future road destination.
- For the rival, retain posterior hand samples able to pay this quote and weight by sample multiplicity. No unlock means zero mass in those samples, not impossibility. The rival spends first on an off-turn reply. A hypothetical counter may never be accepted.
- The hidden-risk column uses at least 25% estimated probability of eight or more points when fewer than eight are visible. [The threat model](../evaluations/goal_v2threat.py) removes publicly played and hero-held development cards, uses inferred Knight odds and excludes already-winning point totals. Its separate finish estimate rose only on 131003011 and 131003120, by about 2.7 and 5.7 percentage points respectively. Small sampled probabilities are uncertain.
- The observed suffix supplies labels only. Never condition a policy or sampled world on the winner, subsequent card draw or actual rival hand. This screen was selected among several candidates. It cannot establish a causal effect of any single veto.

## Decisions worth resampling

- **131003020 and 131003116.** White wanted wheat for two wood, and Orange wanted ore for wood and brick. Neither deal added a rival project in the supported sample. Both rivals still built a city using the bank after refusal and won the trial. Compare the cost imposed with the hero's lost surplus.
- **131003028.** The hero supplied wood for two sheep, drew twice and later built a road. The rival gained draw access in half the supported hands. The hero did not newly cross even the two-draw funding threshold after allowing bank substitutions. The refusal line negotiated three other deals and built a city. Future tests should value the retained cards and the next legal partner.
- **131003029.** Blue offered ore for sheep and wheat to Red on eight visible points. Red took the counter but neither seat bought in its first spending window. Red later won the refusal game. Threat level alone says little about that quote.
- **131003125.** A counter giving sheep for wood and brick was the only refusal that surrendered a newly funded hero build. It closed in control, but the hero did not spend in the first window.
- **131003004 and 131003069.** In the first case the rival had six visible points and three unplayed cards, then built a city after receiving ore. No city followed rejection. In the second case every supported hand gained build access after receiving brick. The control built a road and settlement, the trial only a road. The hero lost both games on that board.

## Reproduction

With the [patched engine](OPENHEX.md) and completed local archive, run the following on one worker. The diagnostic replays prefixes only. It does not play any games.

```sh
PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 python -m unittest tests.test_v3_trade_cases tests.test_v3_restore
PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 python -m evaluations.v3_trade_cases
```

For fresh paired continuations use the [observer adapter](V3_RESTORE.md). Keep both actions on the same sampled assignment and use separate copies. Filter all views and events again for each acting seat. Never send the unfiltered simulator history to a policy.

```python
from evaluations.v3_restore import Archive, restore_observer

archive = Archive(".local/v3/panel1/v3trade")
seed = 131003020
root = archive.decision(seed, archive.steps[seed])
state, history = restore_observer(root.board, root.view, root.events, 812793,
                                  hero=root.hero, simulator_history=True)
```

These are development roots. Reserve new boards for any claims about playing strength.
