# Auction V2 early robber experiment

The challenger in `evaluations.goal_v2block.Candidate` compares the current blockade with all legal combinations of destination and theft victim. Its main question is whether the same player could still afford the next useful purchase if a different input were blocked. It also asks whether a voluntary Knight would release a more valuable blockade. The existing Auction policy remains responsible for later positions, where its finish checks matter more.

## Why the current block matters

I reviewed the [pinned 97-game leader sample](OPENHEX_COMPETITION.md). To isolate early targeting, I counted only decisions with all seats below seven visible points, a sole highest-scoring opponent and the acting bot tied with or behind that opponent. The sampled leaders hit that rival's production on 48 of 67 Knight plays and 56 of 70 mandatory moves. Only three of those 67 Knights moved off that rival's tile, left that rival unblocked and did not free the acting bot's own production. This suggests that simply aiming at the highest score has limited room to help.

An example is [Quo playing Blue on turn 45](https://openhex.io/games/78969d8eef2a4183). Blue used its sixth Knight to move from the six ore to the six wood and stole wood from Red. White, ahead on six public points, had three units of production on the old ore tile. The next four rolls were 11, 9, 2 and 6, and the last paid White three ore and Red two. But Blue held Army with five Knights against Orange's five and Orange held two unknown cards. Protecting the two-point award was a legitimate reason to spend a Knight. The challenger explicitly preserves that option. We cannot infer that keeping the old block would have won the game.

For the historical count I updated the visible scoreboard for placements, upgrades and award transfers. I tracked tile ownership from settlements and cities, resetting the old position on every Knight or forced robber move. A move onto a different tile touching the same leading rival still counts as blocking that rival. Hidden points and later outcomes play no part in identifying a leader.

## Policy

- Use the current seat's filtered resource posterior. Sample 72 aligned scenarios with a fixed local random generator. Each seat uses the same world index in a scenario. Sample thefts by physical card multiplicity and credit the chosen card to the acting hand. Neither the live RNG nor any rival's resource identities enter this calculation.
- Price an unchanged position with no theft and each legal move on paired dice. At each roll position the sample contains two copies of the 36 equally likely dice outcomes. Compute all simultaneous production, reduce the bank and honor partial stock for a sole claimant. A seven ends further projected income for that scenario. The model does not resimulate discards, another theft, intervening trades or rival construction.
- Evaluate each seat at its next build window. Compare cities, settlements, one-road extensions, development purchases, road awards and available combinations, reserving project inputs before valuing whole port exchanges. Score the best attainable project once. Recompute after a theft because losing an ore may make blocking wheat less valuable than it looked before stealing.
- Weight rivals by public points, likely hidden points, proximity to Army, income and hand size. Add a smaller production term beyond the next build window. Reduce that term for rivals who could move the robber with a Knight. Charge an additional cost for blocking our own production.
- Retain Auction's original move unless the projected gain exceeds 0.025 model units for a different tile against the same victim or 0.08 when changing victims. A forced move always uses a legal destination. A voluntary Knight can be deferred if its best destination barely improves the standing block. Never defer this way when freeing our own production, taking Army immediately or defending Army against a tied rival holding unknown cards.
- Fall back to Auction with an absent or stale resource posterior, when our actual score reaches eight or when any opponent shows seven. The scores are decision heuristics, not calibrated win probabilities.

## Regression examples

A player at node 22 touches a six wheat and a nine ore on the test board. The challenger targets ore when that player has three wheat and two ore, then switches to wheat when the hand changes to one wheat and four ore. With two owners on one tile and otherwise equal city-ready hands, changing the public points changes the theft victim. A separate case preserves the wheat blockade against an upgrade when the only alternative theft is an unhelpful brick. Giving the actor an immediate Army claim overrides the hold.

Run `python -m unittest tests.test_v2block` in the ladder environment. The eight focused tests also cover mandatory movement, defense of a tied Army, simultaneous bank shortages, stale memory and hidden substitutions.

## Historical check

I reconstructed each sampled seat's robber destinations with all players below seven visible points and the seat below eight actual points. At each move I rebuilt the position from the event prefix, filtered the history for that seat and replaced other hands with dummy card identities of the correct public sizes. The policy had its own cards and bank totals. I compared Auction and the challenger as if movement were required at that point, separately checking whether the challenger would prefer to save a voluntary Knight. These checks condition on the historical player having chosen to move.

| Sample | Moves | Different move | Different victim | Different tile | Rival output blocked by Auction | Rival output blocked by challenger |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 24 prior Expert games | 68 | 19 | 13 | 17 | 44 | 43 |
| 97 leader seat records | 326 | 123 | 89 | 110 | 246 | 258 |

Output counts production units on the chosen tile over up to four subsequent recorded dice rolls, stopping at the next robber movement. Positions remain frozen, ignoring shortages, purchases, trades and responses. Subsequent rolls enter only after both policies choose. This proxy counts all rival production equally and cannot assess the actual delay to a rival's next purchase. It shows a modest difference in gross denial despite frequent changes of target. Neither policy blocked its own production on those rolls in the Expert sample. In the leader sample Auction blocked one unit of its own production and the challenger blocked zero.

The challenger would save zero of 21 Expert Knights and zero of 146 leader Knights in these snapshots. In the turn 45 example both policies target White on a different tile, releasing five production units on the old tile. Defending Army precludes a hold there. The hold test passes on constructed positions but appears too selective to expect a large gain from it in practice.

## Local pilot

Using the [same twelve development boards and Auction controls](V2_ENGINE.md) with matched streams, the challenger won five games against Auction's three. It retained all three wins and gained seeds 2464103 and 2464109. The exact two-sided paired sign test gives p = 0.50 on the two discordant boards. The pilot is too small to establish a strength gain. The two policies occupied the same rotating seat in separate runs against the same opponent policies.

On the challenger's own trajectories, it changed 18 of 56 eligible destination decisions, including 11 changes of victim. It deferred none of 26 eligible Knight plays. Across those 82 hero decisions, wall time including the base decision was 9.7 ms median, 29.3 ms at the 95th percentile and 52.8 ms maximum. Host load varied. The slowest hero action across all prompts was 218.6 ms.

Keep this isolated for matched validation on fresh boards. The next useful ablation is to retain the new tile selection while fixing the victim to Auction's choice, then measure the rival's subsequent purchase timing in addition to gross resources blocked.
