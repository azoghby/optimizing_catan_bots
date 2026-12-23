# Independent audit of Auction and the OpenHex benchmark

**Protect an immediate win before pricing a deal. Then compare the actions that Auction actually sends.** Auction can propose an exchange that wins the game, cancel it after acceptance, and end the turn. Its resource reconstruction performed well enough that I would prioritize decision ordering and opponent diversity over adding more resource particles.

This is an audit of the existing research policy in `evaluations/goal_auction.py`, using the pinned, patched environment from [the original study](OPENHEX_RESULTS.md#reproduce-and-resume). I used the reference checkout, filtered local games and cached finished replays. No public games or network actions were involved.

## A reproducible missed win

The following synthetic test uses the normal offline test fixture. The scores are injected to isolate the decision. It does not establish how often the problem occurs in ranked play.

1. Start with `tests.test_trades.opening()` and set the current seat's hand to six wood and six brick. Execute roads at (1, 2), (0, 20) and (19, 20) in order. Blue now has a four-edge path.
2. Use `set_public_points` to put Blue on eight and the next seat, Orange, on nine. Use `set_hand` to give Blue one brick and one sheep, Orange one wood and the remaining seats nothing. Pass the available holdings as a synthetic observed payout to `observe_openhex` before each decision.
3. Auction offers sheep for wood. Have Orange accept and the other seats reject. Auction cancels and ends the turn. Force only the confirmation instead and Auction's default follow-up builds road (19, 21) for the win. Road (19, 46) also works.

The cause is in [the shared market policy](../evaluations/goal_opposition.py). `bid` values the exchange at 0.80719 − 0.43859 = 0.36860. `close` subtracts 0.005 × 9 + 0.14 × 3 = 0.465 for the partner's visible score and requires another 0.005. The same terms that earned a proposal now trigger a cancellation. The road project has the same purchase reward whether it claims two points or goes nowhere. The ordinary board planner never sees the post-trade position.

**Candidate.** At own-turn confirmation, first inspect every affordable direct and counter price for a legal, deterministic win. A direct build or immediate award should have priority over all utility penalties. Preserve the winning sequence through the next decision. Keep rival threat pricing for nonwinning deals. Do not apply this override to off-turn acceptances, where the proposer may spend first. The separate [margin experiment](../evaluations/goal_v2margin.py) confirms this example with a valid posterior. At revision cc4cc72 it still falls back to Auction without a posterior. Testing one's own certain finish needs only the hand, bank, eligible development cards and board.

## Resource reconstruction

I combined the [97 complete leader replays](OPENHEX_COMPETITION.md#sample) with all 24 previous Expert matches, including the early replay 3218543055a24830 from the competition cache. The sets have no game ID overlap. For each turn end I projected all four observer views using the pinned reference server's `filter_event_for_player`. Each observer got their own hand, opaque rival hand sizes, the bank and that filtered event prefix. Replay-only transfer identities were used separately to reconstruct the reference hands for scoring. The estimator did not receive the rival identities.

| Sample | Observer views | Compatible posterior | True allocation present | Modal allocation correct | Single allocation |
| --- | ---: | ---: | ---: | ---: | ---: |
| Leaders, 97 games | 25,392 | 25,392 | 25,347 | 21,440 | 17,772 |
| Expert, 24 games | 6,028 | 6,028 | 6,007 | 5,151 | 4,259 |
| Combined | 31,420 | 100% | 99.79% | 84.63% | 70.12% |

All 22,031 single-allocation views were exact. The mean number of misplaced cards per opponent, measured as half the absolute difference summed over resource types between mean and true hand, was 0.121 in the leader sample and 0.117 in Expert's games. The modal estimate uses the first most-frequent sampled allocation on ties. A feasible sample containing the truth does not imply that the bot knows which world is real. The observations are correlated within games. Turn-end coverage does not establish accuracy at every negotiation or during interrupted event streams. The audit measures resources only. Face-down development cards and personal intent remain major sources of uncertainty.

[The inference code](../evaluations/goal_inference.py) conditions on the observer's own cards, public offers, bank, roll payments, steals and hand totals. Unknown thefts create probability-weighted alternatives. The filtered projection also fills hidden cards with arbitrary placeholders. [The search sampler](../experiments/midgame_world.py) replaces those with sampled hands and a newly generated development deck, conditioning on the public fact that play continues. These checks found no route from a real opponent hand to live Auction choices. An important limitation is that its generic development sampler conditions on card supply and score room without using the Knight-holding evidence available elsewhere in the bot.

### Perturbing hidden placeholders

In four additional matched reference games against Normal, seeds 8,220,200 through 8,220,203 with one start per seat, a second Auction agent shadowed every hero action. Both agents received the same filtered view and event history. For the second projection I substituted resource shuffle seed 12345 for 71 and shuffled the synthetic development deck with seed 49 before removing known cards. The real simulator and hero's visible state were unchanged. The two projections differed in opponent resource assignments on 1,320 decisions, development assignments on 798 and deck order on 1,424. These sets overlap. **All 1,447 emitted actions matched**, including 15 search forks. The check covers only positions visited in these games.

## The search and the final move

[The archived fork study](V2_VALUE.md#alternative-moves-played-through-to-a-winner) evaluates the first move selected by search. The [actual Auction policy](../evaluations/goal_opposition.py) can replace a proposed trade, bank trade or pass with another bid. If bidding produces nothing and the chosen move was an offer, it returns a pass. Thus even a fully paired search may rank a different trade than the bot sends. The bridge's `search_stats["switches"]` counts pre-routing changes to the heuristic. It does not verify a change to the resulting API action.

In the original R15 ladder and R17 varied-field trials, 1,024 Auction games recorded 2,639 forks and 163 search switches, about 0.16 switches per game. All 10,556 world comparisons finished. [The gate](../bots/v20.py) restricts comparison to four through eight actual points, one post-roll decision before any other own action, at most two alternatives, and selected action types. In particular an early offer consumes that opportunity, even if it is rejected. No second search is scheduled after a successful purchase or exchange. More rollouts cannot repair skipped branches.

I wrapped Auction's `compare` to retain its input choices and `decide` to compare the actual return against `choices[last_search[1]][0]`. A fresh 48-game diagnostic rotated the hero one seat per seed, 8,220,100 through 8,220,147, with the opponent field cycling Normal, Mixed, Rival every four games. I used the matched local driver with its 6,000-action ceiling. All 15,521 projected hero decisions produced a compatible hand posterior and all 112 forks finished four worlds.

| Field, 16 games each | Forks | Final move differed from selected move | Selected offer changed | Selected bank payment changed | Search switches surviving routing |
| --- | ---: | ---: | ---: | ---: | ---: |
| Normal | 36 | 23 | 20 / 20 | 1 / 1 | 1 / 1 |
| Mixed | 33 | 15 | 11 / 12 | 1 / 1 | 0 / 0 |
| Rival | 43 | 30 | 20 / 21 | 3 / 4 | 3 / 5 |
| Combined | 112 | 68 | 51 / 53 | 5 / 6 | 4 / 6 |

The router replaced **60.7% of selected moves**, including 96.2% of selected offers. Four of the six changes from the heuristic reached the final action intact. On seed 8,220,135, search preferred a pass over buying a development card on one decision and a bank exchange over a pass on another. Both became player offers. These figures describe a mechanical disconnect. They do not establish whether routing helps or hurts win rate. An override can still affect which action ultimately reaches the table.

**Candidate.** Generate one actual Auction bid from the filtered supplier posterior. Compare that exact bid with the legal bank exchange, build and pass choices before dispatch. Deduplicate the final API terms, retain a no-search fallback, and count changes after routing. Allow one later comparison only after a material hand change and while the time budget permits. Use an additional comparison at identical runtime to isolate the value of changing the decision window.

## Where the benchmark transfers poorly

The [local reference driver](../evaluations/hexbridge/local.py) uses the official game rules and separates dice, development draws and theft randomness between matched games. The acting agent receives a filtered seat view. A common random draw can still have a different meaning after the policies change the hand, deck or action sequence. The [arena](../evaluations/goal_arena.py) rotates the hero across distinct seeds. It does not play each board from all four seats. Its ladder opponents use fixed positions for aggressive bidding and countering, so a hero occupying that seat also removes that style. Use independent permutations of rival styles and seat order for confirmation. If the same board is reused across seats, bootstrap by board.

The local driver answers all eligible rivals serially ahead of the proposer. [The hosted client](../evaluations/hexbridge/ladder.py) can wait up to four seconds for a response set, subject to the available clock. It disables new original offers below 15 seconds, and can replace an already generated proposal with a pass below 12 seconds. The local timing metric excludes server delay and waiting for answers. Trial outcomes give no evidence that 12 proposals per turn are affordable on every hosted clock.

| Opponent setting | Games | Auction offers | Own-turn deals | Net cards | Rival offers per seat | Rival counters per seat |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| R17 Normal | 384 | 130.25 | 14.27 | +4.84 | 8.45 | 24.75 |
| R17 Mixed | 384 | 133.82 | 11.96 | +3.10 | 8.64 | 20.33 |
| R15 ladder | 256 | 124.46 | 12.73 | +2.73 | 49.05 | 7.26 |
| Hosted Auction, games 21–24 | 4 | 125.25 | 10.75 | +1.00 | 17.25 | 8.50 |

All values after the game count are per-game means. The hosted sample is very small. None of these fields reproduces both the rival offer volume and the net cards Auction obtained in those four games. The benchmarks are useful for regression testing. Extrapolating a leaderboard rank from them would be unreliable.

### Multiple live prices

Of 13,424 original offers in the 97 leader games, 6,934 arrived while another original was still open. Most of these were from the other seats. The four sampled leaders themselves posted only 22 overlapping originals in 3,412 attempts. More relevant to choosing among replies, **3,335 of 8,157 counters** arrived while that responder already had a live counter for that same original. Of 338 completed counteroffers, 45 had a later sibling proposed while they were open. This is evidence that earlier prices can be useful. It does not establish which offers were still available at the actual decision instant.

[Seat.trade](../evaluations/hexbridge/agent.py) keeps the last matching counter per seat for an open original. After the original closes it keeps the first per seat for the current decision. The simulated action generator also favors a direct acceptance if that partner both accepts and counters. Multiple prices can disappear from comparison even though the platform accepts a specific trade ID. No sibling-counter cases appeared among the 64 counteroffers responding to Auction's 501 originals in its last four games. The risk depends on opponent style.

**Candidate.** Evaluate all affordable standing prices by trade ID, including counter-only menus. Before committing, recheck that the price is still active. Introduce a local stress field that can post multiple counters, close early or delay a response. Compare realized deals, net cards, outright wins and time spent waiting.

## Engine differences worth keeping under test

The pinned OpenHex reference pays a solitary claimant the remaining stock on a shortage. The Catanatron rollout pays nothing in that case. OpenHex checks victory for the active player, whereas the rollout checks all seats. A settlement cutting a road could award two points to an inactive rival. The existing bridge already avoids some incompatible root positions. Across the 121 audited replays I found no partial sole-claim payouts in 7,972 rolls and no award taking an inactive player to ten. All 2,091 bank exchanges received exactly one card, although OpenHex also supports larger bundles. These differences merit targeted tests and have lower priority than the observed trade and routing issues.
