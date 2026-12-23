# Auction V2 selective premium bids

[Trim](../evaluations/goal_v2trim.py) tests a narrow question. Can Auction skip repeated requests for two cards while keeping the profitable exchanges that make its aggressive bidding useful?

The [R20 experiment](AUCTION_V2_PROGRESS.md#1919-utc--r20-and-r21) stopped bidding when a late price scored poorly. It reduced originals from 130.32 to 112.80 per game, own-turn trades from 13.13 to 12.31 and net cards from +3.91 to +3.44. A low probability of closing one price said little about later alternatives or a useful counter.

## Historical prices

I grouped the 13,424 originals in the [97 completed leader replays](OPENHEX_COMPETITION.md#sample) by the number of cards offered and requested. An execution on the original trade ID counts as direct. Executions on a counter ID count toward its parent once. Other bundle sizes are omitted from the table.

| Proposer pays → asks | Originals | Direct deals | Deals on a counter | Total conversion |
| --- | ---: | ---: | ---: | ---: |
| 1 → 1 | 5,170 | 580 | 236 | 15.8% |
| 1 → 2 | 3,842 | 45 | 9 | 1.4% |
| 2 → 1 | 1,727 | 432 | 76 | 29.4% |
| 3 → 2 | 756 | 52 | 3 | 7.3% |

The four sampled leaders themselves initiated only 83 of the 3,842 one-for-two prices. Three closed directly. Opponent style matters. In nine local Auction games, 819 of 1,072 originals asked for two cards in return for one. Of those 819 offers, 39 closed directly and another 37 led to a counter that executed. Those sequences earned 45 net cards on the active turn. Dropping this entire class of prices would be costly against these local opponents.

## Decision rule

The candidate filters only Auction's own one-for-two bids, before eight actual points, when current seat-visible hand estimates are available. It checks every sampled hand of every rival that can supply the whole pair. A single feasible hand can keep the offer in play.

- For that hand the exchange must strictly reduce the supplier's estimated position value under [Auction's project heuristic](../evaluations/goal_opposition.py). This approximates the supplier's incentives.
- That supplier must have refused the same payment for just one of the two requested cards, or declined two distinct requests for the same payment that each included at least one of the two requested cards. A refusal counts only in worlds where that supplier had all the requested cards.
- Only explicit rejections of this player's offers are evidence. A counter or acceptance clears that seat's refusals. A completed trade, bank exchange, build, roll or any other material move clears the whole history. Cancellation and silence supply no negative evidence.

For example, suppose Orange can pay wood, brick and wheat. Orange declines sheep for wood plus wheat, then sheep for brick plus wheat. The next proposal is sheep for wood plus brick. If Orange loses value under that price and every other plausible supplier meets the same tests, Trim skips it. If Orange might lack wheat, both earlier refusals could be about affordability, and the new price stays available.

The filter keeps the original score order inside the remaining proposal budget. It can move past a failed price to a useful concession. If all prices inside the remaining window fail the test, Auction can use its normal fallback. Skipped offers do not appear as rejections. Passing the filter does not guarantee an acceptance or a favorable result. A player who cannot supply the whole bundle may still counter.

The [unit tests](../tests/test_v2trim.py) include the combination `class Candidate(Win, Margin, Trim)`. A verified finish still has first priority and Margin still chooses among standing prices. Trim leaves the existing board search, confirmation and off-turn responses in place. It is isolated from the browser and ranked defaults.

## Checks

Run `python -m unittest tests.test_v2trim` in the [research environment](OPENHEX_RESULTS.md#reproduce-and-resume). All ten tests passed.

I logged Auction's actual prices in nine local games on seeds 8341500 through 8341508 using matched streams and seats cycling from zero. The first four games used Normal, the next four Mixed and the ninth the transfer field. For each candidate price, I recorded the proposer-visible posterior and supplier project gains before any answer. I replayed the refusal filter without counting replies to prices it would skip. I attached outcomes afterward using the original and counter IDs. The filter flagged 127 of 1,072 offers (11.8%). None executed directly. One produced an even counter that executed. These games informed development. This check holds the sequence of states fixed, so it cannot estimate the effect on wins or future prices.

### Full-game smoke test

In 16 matched pairs the filter preserved net cards but **did not establish a meaningful reduction in bidding**. The games lasted longer under Trim, and its active player submitted almost as many offers per roll. The extra price slots after a material change, a new negotiation history and different follow-up moves can all affect this comparison. Keep the candidate experimental.

| Eight-pair set | Policy | Wins | Originals | Hero rolls | Originals per roll | Own-turn deals | Net cards across all trades |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Development | Auction | 4 | 964 | 118 | 8.17 | 112 | +49 |
| Development | Trim | 3 | 999 | 125 | 7.99 | 118 | +61 |
| Fresh | Auction | 1 | 891 | 117 | 7.62 | 96 | +21 |
| Fresh | Trim | 4 | 958 | 126 | 7.60 | 99 | +30 |

The development set reused the first eight logged Auction games. The fresh set produced three gains and no losses, two-sided exact paired p = 0.25. Across both sets Trim gained four wins and lost two, two-sided p = 0.6875. The development boards preclude treating the combined result as confirmation. In the fresh set, median per-game p95 was 34.7 ms for Auction and 37.2 ms for Trim, with worst decisions of 326 and 501 ms on a shared host. All 29,907 actions across 32 local games executed. No ranked play was involved.

To repeat each block, run the following under the same pinned engine. The arena uses one seat rotation against Normal and the next against Mixed in each block.

```sh
python -m evaluations.goal_arena auction v2trim --games 8 --workers 1 --seed 8341500 --out .local/trim-development --matched
python -m evaluations.goal_arena auction v2trim --games 8 --workers 1 --seed 8341512 --out .local/trim-fresh --matched
```

The earlier observation run also attempted a second transfer game on seed 8341509. It exposed a separate `wheat_premium` test opponent error accessing `player.color` on a `super()` proxy at the time of the study. That run had no completed game and supplied no rows for this analysis. The transfer field is excluded from both matched sets.
