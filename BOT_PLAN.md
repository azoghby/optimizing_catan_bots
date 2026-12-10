# Catan Winter Project

## Product

Build one local decision engine for classic four-player Catan, with two entry points. A human can start a fresh offline game against three bots, or hand an existing seat to a bot and reclaim it. The latter is the signature demo. Success means protecting that seat's chance of winning while making decisions the other three players can understand. Actual Colonist integration depends on cooperation from their team.

## Milestone 1 — Run and replay a fair local game

Start with Python and evaluate Catanatron as the simulator. Pin the revision. Inspect its license, player interface, implemented rules, domestic trade support and replay behavior. Record any gaps affecting later milestones. Prefer a thin adapter or a focused extension. If reuse requires a full rewrite, document the blocker before committing to a new engine.

The simulator owns full state, validates moves and resolves chance. The policy gets a seat-specific observation, visible event history and legal choices for the current decision. It returns an action and a short explanation. Never pass the simulator object to our policy. The policy has its own random stream, independent of future dice, steals and deck order. Enumerating a trade proposal must not reveal whether another player can fill it.

Deliver a single documented command for a seeded four-bot game, a replay command, a simple production-first baseline, and a batch runner. Check 100 seeded games for illegal moves, hangs and identical replay results on rerun. Report unfinished games explicitly. Test two states with identical observations and different hidden hands or deck orders. With the same policy seed, the observation, legal choices and selected action must match whenever the acting player cannot distinguish the states.

## Milestone 2 — Make the first two settlements matter

Rank settlement and road pairs. Score expected production, resource mix, number diversity, reachable expansion, competition for those sites, port economics and the starting hand from placement two. Evaluate each first pick with plausible remaining second picks under snake order. A fourth-seat player can plan both picks together. Measure the time to the first useful build as well as final win rate.

Create hand-designed opening puzzles with two or more plausible choices and reasons a human might prefer each. Include a high-output pair with no wheat, a weaker-looking pick that secures the only expansion, and a port that would consume the same resource the player needs to build. Show the best three options and the assumptions that change their order.

## Milestone 3 — Plan turns and track fair evidence

Use one evaluator for building, saving, buying development cards and trading. Estimate time to a small set of goals such as a city, a contested settlement or a credible army win. Include the cost of spending resources earmarked for another goal, discard exposure above seven cards and the risk that another player reaches the site first. Compare short action sequences so ordering a trade and a build correctly is possible. Start with explainable weighted scores. Add sampled lookahead only where recorded positions show it improves decisions within the time budget.

Track known production and public spending. Update hidden hands using only events visible to this seat under the chosen rules. Keep possibilities after an unseen steal or discard. For a knight or seven, compare tiles by opponent production lost and own production blocked, then compare eligible victims by threat and the probability of stealing a useful card. Buy development cards using the expected value of possible draws. Play held cards with their timing rules, including pre-roll knights, newly bought cards, the one-card limit and victory-point exceptions. Include puzzles for holding a knight, pursuing Largest Army and using Monopoly under uncertainty.

## Milestone 4 — Negotiate trades worth making

Start with bounded one-for-one and two-for-one offers. Re-score both hands from each seat's perspective using only its available evidence. Compare against waiting, bank or port trades, and alternative partners. Estimate how much the other player's next build changes the race. Suggest, accept, decline or counter. Cap offers per turn and avoid repeating rejected terms unless something material changes.

Test a surplus-for-scarcity deal before either side can build, a deal that helps a trailing partner, and an offer that might hand the leader a win. For each fixture, change the port, partner or production number and check that the decision can change for the expected reason.

## Milestone 5 — Play offline and take over a seat

Build a minimal local human-playable interface after the policy can complete games. Expose the board, hand, legal actions and trade responses. Run a full game without network access after installation. For takeover, restore the seat's own hand, public board and legitimately available history. Handle missing history by widening uncertainty. Transfer control at the next unresolved decision, including a pending discard, steal or trade. Tag decisions with a seat-control version so a late bot action cannot execute after the human returns.

Demonstrate takeover and return during one turn. Compare uninterrupted play and takeover from the same saved position. Verify no extra action, lost resources or information gain at handoff.

## Evidence for a Colonist conversation

Keep separate development and held-out board seeds. Rotate seats on the same boards against the same opponent lineups. Compare first with the simple baseline, then against a stronger independent simulator opponent and consenting local human players. Report win rates and uncertainty grouped by board seed, median and 95th-percentile decision time on a named machine, trade repetition and failure counts. Compare takeover policies from identical midgame snapshots. Ask players to flag moves that felt arbitrary or favored one opponent. Preserve disputed positions as regression cases. Benchmark claims should name the bots actually tested.

Package a playable offline demo, a two-minute takeover recording, several annotated decisions and a one-page benchmark. Invite Colonist to evaluate the policy on positions they choose. Use locally generated games and opt-in playtests throughout.

## First Codex task

Read this file and implement Milestone 1 only. Inspect Catanatron first, verify its capabilities against the milestone, then build the smallest runnable local simulator adapter, seat observation, baseline and replay harness. Run the acceptance checks, show the exact commands and results, and list rule or information gaps affecting the opening, trading and takeover milestones.

## References

- [Official base-game rules](https://www.catan.com/understand-catan/game-rules)
- [Catanatron simulator and AI](https://github.com/bcollazo/catanatron)
- [Colonist's November 2026 statement on bots and planned improvements](https://blog.colonist.io/cheat-bots-in-colonist/)
