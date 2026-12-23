# Reach #1 on the OpenHex four-player leaderboard

Make CatanOfflineExpert the strongest bot on the OpenHex four-player ladder. Treat this as an autonomous, multi-hour research and engineering project. Aim for 6–12 hours of productive work when the session allows. Prioritize measured playing strength over development speed. Treat first place as the objective and report the actual result honestly.

## Establish the baseline

Start from the most complete available project checkout. Check the local branch and unpublished commits before changing anything. Read docs/OPENHEX.md if available. Record the strongest validated version, its commit and configuration, current public rating, uncertainty, ranking, games played and recent opponents. Preserve a reproducible baseline and keep experiments separate from stable releases.

## Research the competition

Study public replays from leading OpenHex bots, including games they lost. Identify decisions that distinguish elite play from ours. Research advanced Catan strategy, Monte Carlo tree search, reinforcement learning, opponent modeling and imperfect-information game theory. Look for weaknesses beyond those listed here. Turn findings into testable hypotheses and cite the evidence.

## Divide the work

Use as many specialized parallel subagents as are useful for research, implementation, simulation, evaluation and independent review. Give each a clear question, ownership of files and a measurable test. Coordinate shared changes and reserve one owner for the ranked client. Keep useful work moving while simulations run.

Investigate every major decision area.

- Score initial settlements and roads together. Consider expansion, resource scarcity, number diversity, ports and realistic paths to ten points.
- Compare multi-turn city, development, expansion and hybrid plans. Adapt as the board changes.
- Value resources by what they unlock, available substitutes and the cost of waiting.
- Improve trading, negotiation and counteroffers. Estimate both players' gains, likely holdings and follow-up moves. Avoid repeated impossible demands and test whether a deal enables a rival to finish.
- Infer opponents' hands, development cards, intentions and behavior using only information available to the acting player.
- Improve robber targets, theft choices and Knight timing. Compare purchases denied after the likely theft. For example, a rival who just gained ore may now need wheat. Account for other hexes, ports, bank shortages and imminent threats.
- Improve development card purchases and use, including Monopoly, Road Building and opportunities to convert cards into points.
- Anticipate Longest Road and Largest Army races, ties, captures and defenses. Check whether another play scores more than a Knight.
- Exploit ports and bank trades to fund multi-step builds.
- Search for immediate wins, hidden points, multi-point finishes and ways to prevent opponents winning.
- Improve search depth, simulation fidelity and computational efficiency within actual move deadlines.

Explore new architectures when the existing approach limits performance.

## Learn from games and decisions

Inventory available historical games, self-play data, decision records and public replays. Identify recurring mistakes and reconstruct critical positions. Compare the chosen move against legal alternatives through counterfactual simulations. Separate poor decisions from unlucky outcomes. Explore training on high-quality decisions, strong opponents and improved self-play targets. Avoid copying mistakes or leaking hidden information, future events or evaluation data into decisions.

Build a reusable pipeline for collecting positions, evaluating alternatives, training candidates and checking regressions across versions.

## Benchmark rigorously

Run thousands of local self-play games where practical. Use matched seeds, rotating seats, diverse opponent styles and held-out boards. Compare with the strongest previous version. Test individual improvements independently and together. Repeat timed trials to measure variability. Record versions, seeds, opponents, seats, sample sizes, win rates, uncertainty, decision times, timeouts and invalid actions.

Optimize for win probability even when a strategy looks unconventional. Inspect losses individually and aggregate recurring failure modes. Check that gains generalize. Keep inconclusive or unsuccessful experiments isolated. Retain useful regression tests even when a candidate fails.

## Compete on OpenHex

Use the existing CatanOfflineExpert account for additional public ranked four-player games in accordance with OpenHex rules. Validate promising versions locally first. Check for an active game before joining a queue, avoid duplicate clients and keep each entered game running to completion. Protect credentials and keep them out of the repository and logs.

Track game links, exact policy revisions, opponents, results, rating, uncertainty and ranking over time. Analyze every ranked loss. Verify that trades actually execute, distinguish accepted offers from completed deals and check the adapter for missed actions or disconnects. Use the findings to guide the next experiments. Avoid spending ranked games on unvalidated changes.

## Iterate autonomously

Repeat research, hypothesis, implementation, simulation, evaluation, failure analysis and revision. Develop successive versions as useful. Continue beyond the first successful improvement or benchmark while meaningful work remains. Use available local compute responsibly, leaving capacity for live decisions. Make routine engineering decisions independently. Commit meaningful improvements and preserve stable versions. Never cheat, use hidden opponent information, exploit platform vulnerabilities or purchase additional computing resources without approval.

Maintain a progress log with commands, results, decisions and the next experiment so work can resume after interruptions. If time or resources run out, record unfinished work and the exact restart point.

## Report the outcome

Deliver a report covering starting and ending playing strength, OpenHex rating and ranking progression, significant changes and measured effects, failed experiments and lessons, remaining weaknesses, the strongest validated version and recommendations for reaching or maintaining first place. Distinguish local evidence from ranked results. Include reproducible commands, relevant commits and replay links.
