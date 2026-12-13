# Start here, 6.3 — Catan practice bots

Prepared December 12, 2026. This is an engineering handoff for Alex’s next coding session. The strategy and experiment snapshot is main at [a1b7220](https://github.com/azoghby/optimizing_catan_bots/commit/a1b7220c4231ed67896e2ea46e42f592cb075299). Start by checking the current HEAD for subsequent work.

## What Alex wants

Build an offline four-player base Catan game where each opponent pursues ten points, trades and counteroffers, adapts when its plan gets blocked, and makes decisions a strong human can recognize. Alex wants measurable improvements across the whole game and practice turns he can personally play and annotate. He has already emailed someone at Colonist. The longer-term pitch is a replacement seat that keeps playing and negotiating when a human disconnects and can give control back when the human returns. That integration and live takeover are future work. The finished-game practice fork is a different feature that already works.

The [original product plan](BOT_PLAN.md) gives the long-term milestones. The [current README](../README.md) is the public entry point. The [public GitHub repository](https://github.com/azoghby/optimizing_catan_bots) was originally private and named catan-winter-project. Use optimizing_catan_bots and the v_N release names. The old WINTER registry alias exists for saved games.

## First ten minutes on this machine

Local root: `/Users/alexzoghby/Documents/ChatGPT/Catan Winter Project`. Run commands there. The server binds to [the local table](http://127.0.0.1:5071). Check it before starting another listener.

```sh
git status -sb
git log -3 --oneline
git tag --list 'v_*' | sort -V
curl -fsS http://127.0.0.1:5071/api/players
```

For a fresh machine, clone the full Git history, install Git, uv, Node and npm, then run `./setup.sh` once online. Setup checks out Catanatron at `ecf931181b9a65bb4116a2153fb78c16f1438e00`, applies the versioned files in `patches/`, installs Python dependencies and builds the browser UI. Launch with `./play.sh`. The full clone matters because historical opponents are exported from Git on demand. After setup the game runs offline.

Choose **Base**, **Human**, and three **v_17** seats for recommended practice. The default table uses v_9. Slow pace waits three seconds; Manual exposes each bot move. Click an outlined intersection then a connected road during placement. Domestic offers, counteroffers and confirmations are separate from maritime trades. Saved games persist in `games.sqlite`; reopen the game URL after restarting. Under **Saved moves**, bookmark a move and add a note. Board, hand sizes, dev counts and score display must retain seat-appropriate privacy.

| Task | From project root |
| --- | --- |
| Run the regression suite | `PYTHONHASHSEED=0 PYTHONPATH=.upstream/catanatron .venv/bin/python -m unittest discover` |
| List local bookmarks and notes | `./review.sh` |
| Scan the last finished game for alternative decisions | `./review.sh --scan` |
| Inspect or play a particular finished decision | `./review.sh GAME_ID MOVE` or `./practice-turn.sh GAME_ID MOVE --seed 42` |
| Recreate the public examples | `./practice-turn.sh --example cards --seed 42`; also try `city`, `army`, or `city-site` |
| Generate new frozen-bot games and review alternatives | `./self-review.sh` |
| Learn and challenge the local champion | `./learn.sh --rounds 3`, or `./learn.sh --continuous` until interrupted |

A practice command prints a new URL. Move numbers are one-based; the fork starts just before that move. The actor becomes human Red. Running twice with the same seed creates independent saves with matched starting hands and future random seeds. A simulated strategy comparison instead samples plausible hidden hands. Keep personal saves, notes, raw training data and local reports out of Git. The checked-in studies use public seeds where possible.

## Read the code by decision

| When a seat needs to… | Read first | What to preserve |
| --- | --- | --- |
| Decide what it knows | [player.py](../bots/player.py), [card_memory.py](../bots/card_memory.py) | The adapter sees engine state; strategy consumes own hand, public board, legal moves and inferred rival holdings. Separate memory per seat. Hidden steals/discards introduce uncertainty. |
| Choose and order actions | [bot.py](../bots/bot.py), [turn_search.py](../bots/turn_search.py) | Replan after a trade or draw. Check forced wins, bank exchanges, piece limits, new port access and roads that connect or cut a network. The search is bounded for interactive latency. |
| Draft a pair and expand | [opening_plan.py](../bots/opening_plan.py), [land_strategy.py](../bots/land_strategy.py), [production_forecast.py](../bots/production_forecast.py) | Predict intervening snake picks, value complementary production and practical ports, distinguish contested targets, and allow waiting. The one-round forecast conditions on a fixed board and robber. |
| Negotiate | [trade_policy.py](../bots/trade_policy.py), [bot.py](../bots/bot.py) | Separate proposer and recipient incentives. Normal turns have bounded offers. Reserve the target build before counting port exports. Confirmation, rejection and revised terms can change the follow-up. |
| Decide who can win or whom to rob | [intelligence.py](../bots/intelligence.py), [race_search.py](../bots/race_search.py) | A visible points leader and the next likely winner can be different seats. Value the blocked hex and eligible victim separately. Check alternate routes for the rival. |
| Buy, play or hold a card | [development.py](../bots/development.py), [army_draw.py](../bots/army_draw.py) | Include own hidden VP, deck uncertainty, Army holder and tie rules, opportunity cost of delaying a city, one playable action card per turn, and whether an award wins immediately. |
| Serve and reproduce games | [server.py](../server.py), [versions.py](../versions.py), [practice/](../practice/) | Local registry, immutable historical opponents, perspective filtering, save compatibility and private notes. Edit source patches or project files for lasting changes. |
| Learn from a move | [eval_self_review.py](../evaluations/eval_self_review.py), [midgame_world.py](../experiments/midgame_world.py), [eval_replay_learning.py](../evaluations/eval_replay_learning.py) | Shared plausible hidden allocations, dice and decks across alternative first moves. Train on supporting and contrary outcomes. Recheck screened findings on fresh worlds. |

## How we got here

The tagged [version-by-version history](development-history.md) includes the commands and earlier league results. Read these groups in order if changing historical behavior:

- **v_1–v_5** established full four-player play, mixed-resource offers, expansion roads, partner estimates, counteroffers, threats, ports and card timing.
- **v_6–v_8** added snake-draft forecasting, hand memory, multi-build search, build-aware discard choices, trade sequencing, city investment timing and last-pick denial. DandyDrew games informed hypotheses; the expert exam uses partial reconstructions of two filmed games. [Expert exam](EXPERT_EXAM.md)
- **v_9–v_12** modeled likely return picks, tested coastal pairs and what their ports can fund, ran an evolutionary league, and added observed trade responses and confirmed finishing sequences. Coverage of all five resources, seat order, production and opening tempo are distinct variables. [Opening and trade study](OPENING_AND_TRADE_STUDY.md)
- **v_13–v_16** moved toward actual practice-game problems: road award durability, contested sites, Knight timing, patient free roads, trade pricing by recipient, preserving expansion materials, negotiated finishes, robber defense and switching plans. Eleven bookmarks from a finished v_13 game drove the v_14 study. The v_16 finish predictor was fitted offline on 360 v_15 games and estimates whether a rival can win before the observer’s next turn. [v_13](V13_RESULTS.md) · [v_14](V14_RESULTS.md) · [v_15](V15_RESULTS.md) · [v_16](V16_RESULTS.md)
- **v_17** models Army races when deciding between city and development, estimates VP draw odds, and can negotiate toward a bank or port exchange before building. For example, with two wood, four sheep and two wheat, trade wood for a fifth sheep, then exchange four sheep for brick and still afford a settlement. [v_17 results](V17_RESULTS.md)

## Evidence ledger — what deserves to survive the handoff

| Question | Result and interpretation |
| --- | --- |
| Did v_17 improve city-versus-card decisions? | On 80 selected boards with disagreement, buying development won 410/1,280 matched futures versus 336 for the city; +5.78 percentage points, paired 95% interval +2.58 to +9.06. On 360 separate whole-game boards v_17 won 103, v_16 won 104. This is evidence for those decisions, with overall strength unresolved. |
| Can reviewing games discover mistakes? | From 36 v_17 games, 2,138 eligible decisions, 72 sampled and 2,598 continuations, one alternative survived independent testing. Board 824003, move 353: buying development won 18/96 versus 4/96 for offering the last ore for another brick with two Knights played. Another apparent six-world finding reversed on 48 fresh worlds. [Self-review](SELF_REVIEW.md) |
| Does learning actually change future play? | Four rounds played 128 source games, sampled 560 positions and completed 5,648 continuations. Round three learned to buy before certain player offers (106 wins vs 104 on 360 boards). Round four played with that rule, dropped it, and learned to buy before certain maritime exchanges in an Army race (104 vs 101). Neither cleared promotion. The learner currently generalizes trade-versus-development contexts; openings and other areas still use their own policies. [Learning loop](REPLAY_LEARNING.md) |
| Should we change where cities go? | Across 145 boards where placements differed, the new site won 521/1,740 futures, v_17’s site 515. Fresh whole games were 114 vs 111 out of 360, paired interval −1.11 to +2.78 percentage points. Site choice remains experimental. [City study](CITY_FOLLOWUP.md) |
| Which held development card should be played? | Across 144 source games, 243 comparisons and 2,916 continuations tested playing, holding and choosing among card types. Board 874027 move 264: at four points, Plenty for brick and ore opened a road plus settlement; it won 71/96 fresh futures vs 59 for Monopoly on sheep and 54 for four wood banked for brick. The pre-roll timing policy tied v_17 at 108/360; the separate port-aware resource-card policy won 96 vs 98/360. Both remain experimental. [Card timing](CARD_TIMING.md) |
| How much historical data is available? | The midgame census replayed 1,180,054 actions and reproduced 2,637 archived simulator winners. 51,628 positions had multiple affordable build families. The expensive labeled subset had 320 positions on 258 boards and 8,200 continuations; 156 positions tied for highest win count. Aggregate-only experiments cannot be reconstructed as individual games. [Corpus, selection and model fit](MIDGAME_LEARNING.md) |

## What to build next

**Recommended first sprint for 6.3: teach the bot to price the opportunity it loses by choosing a purchase.** A card can be best when a Knight keeps Army within reach; on the same hand a settlement can be best if a rival takes its only site before the next turn. The last two experiments changed individual tactics with little measurable whole-game effect. The next candidate should compare credible routes to ten from the same position.

1. **Mine the disagreements first.** Start from the midgame census and new frozen v_17 games. Sample positions with a real choice between development, a city, a contested settlement, or a trade toward one. Record own actual points, public rival points, Knight counts and holder, piece inventory, legal sites, port ratios, and whether a rival can settle first. Group by source board before train/validation splitting.
2. **Test one change in the board at a time.** Keep the same hand and give the rival access to the last site; repeat with a ready reserve Knight, then with an imminent rival finish. Record the chosen first move, the succeeding build or award, and whether it happened before the rival acted. Check hand privacy by changing unseen holdings while holding the seat’s observations fixed.
3. **Compare plans through their consequences.** Run plausible first actions to a winner on shared futures, then recheck favorable moves on fresh futures. Include the mundane option to end the turn and the ordinary bank trade. Separate evidence of faster purchasing from evidence of more wins. Evaluate actual partner responses before assuming a trade succeeds.
4. **Keep the promising change opt-in until the full-game comparison.** Use new seed ranges, rotate seats, include historical bots and different trade styles, and compare against the incumbent. Use the existing 360-board evaluator, report paired uncertainty by board, completion, p95 latency, and which wins flipped. Existing release criteria include positive lower bounds against both references, all games completed, and p95 at most 50 ms. The replay learner also tests the champion with a decreasing error budget across rounds. Log ties and regressions.
5. **Follow the next human practice game.** Use Slow or Manual pace, save exact move numbers and notes, and review after the game finishes. Look especially for a bot protecting a mediocre project after the board changes, helping a rival win through trade, or declining a useful deal because its payoff takes two steps. Turn repeatable issues into small regression positions.
6. **Later product milestone: local takeover and reclaim.** Persist the seat identity and game cursor, switch controller only at a legal decision boundary, and exercise disconnects mid-negotiation, robber selection and multi-step card play. Verify no duplicated turn, unconfirmed transfer, lost private hand or exposure of another seat’s information. Start with the local engine. Coordinate external integration with Colonist if the conversation progresses.

## Restart verification and local state

At handoff, the public remote and local main agreed on the strategy snapshot, all 147 regression tests passed, and the practice server answered on port 5071. The interrupted robber UI check was rerun against an isolated temporary game on port 5083. In headless Chrome, Red chose a hex with White and Orange as eligible victims, cancelled once without advancing the game, then selected Orange. The engine recorded the intended victim. The temporary fixture was stopped. No running training or evaluation job is required to use this handoff. Resume training from the persisted round history when desired.

## Suggested opening prompt for the new session

> Read docs/HANDOFF_6_3.md, then inspect the current repo and the v_17 release. Start with the route-to-ten purchase sprint. Find a recurring disagreement in real or reproducible games, implement one seat-fair challenger, and show me a position where changing one fact changes the move. Compare matched continuations and fresh mixed-table games, preserve offline play and private notes, and commit and push verified work. Tell me what improved, what is still uncertain, and give me a turn I can play myself.
