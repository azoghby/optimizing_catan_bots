# Auction V3 research ledger

## 2026-12-26 17:45 UTC · prespecified protocol

Start c26979f, research/auction-v3. Freeze evaluations.goal_auctionv22.Candidate (verified identical to Rwealth). Python 3.12.15, NumPy 2.5.5, NetworkX 3.7, patched Catanatron 3.3.0, OpenHex ae15139add42f618cdf32b612b25602cb6470735, PYTHONHASHSEED=0, OPENBLAS_NUM_THREADS=1. Ten cores, 16 GiB memory, 24 GiB free disk, battery 39%. Only light checks and cached work until AC power. No other Python jobs, no public play. Four-player leaderboard computed 17:41:09 UTC showed AuctionV22 #26 (1583.43, 20 games), theoryv2 first at 1865.49.

Reproduced both deal panels from checked-in data and passed 13 focused tests. General −1.57 pp, exploratory late +2.94 pp, no promotion. The two panels overlap. Cache includes all 20 V2.2 ranked games. Use archived data and 130000000–130999999 for training, 131000000–131999999 for throughput and exploratory screens, 132000000–132999999 for selection. Reserve 139000000–139001023 for a single final challenge, no inspection before freeze. Never use final boards for training. Rotate all four seats in complete blocks. Assign distinct seed blocks per stage. Every future from one root stays with that root.

Primary endpoint is the paired difference in full-game hero wins across 1,024 unseen boards with equal counts for Normal, Mixed, Resistant and a new lineup (V2.2, low-trade and another strategic rival). Aim for 64–256 boards per exploratory screen, then at least 256 independent selection boards, using fresh seeds. Start with throughput and two generations of paired decision training. Use at least eight futures per priority position where feasible. Log failed trials. Do not substitute branched outcomes for full wins.

Require a positive lower 95% board bootstrap bound, paired exact p below .05, gains in at least two fields, no field worse by more than 3 pp and no seat worse by more than 5 pp. Require zero illegal moves, timeouts or unhandled exceptions, all discordant summaries reproduced, pooled hero p99 no more than max(1.25 times incumbent, incumbent + 25 ms), max below 3 s and recorded incomplete search or fallback rates no more than 0.5 pp above control. Retain uncertainty when no changes occur. Use an independent review before promotion. If no candidate qualifies for confirmation, leave the reserve untouched. Keep all ranked aliases unchanged.

## 17:52 UTC · replay and literature audit

From the [4p leaderboard](https://openhex.io/leaderboard/4p), sampled ten recent games per focal player and deduplicated to 42 games. Count each focal player also when encountered in another sample. In the completed, no-departure sample [theoryv2](https://openhex.io/games/7001ea1bf0bb4721) averaged 563.5 offers in 11 wins and 517.8 in four losses. [Daddy-o 1.0](https://openhex.io/games/17eeae3760ee4109) averaged 18 in five wins and 22.5 in six losses. [Nimbus-A5](https://openhex.io/games/7900ac23662a47af) averaged 6.2 closed deals in five wins and 7.6 in 12 losses. Shared games, match duration and selection confound these comparisons. Test response probabilities by terms and prior behavior. Do not optimize offer count.

- [Szita et al.](https://spronck.net/pubs/ACG12Szita.pdf) motivate testing selective search against a static policy on settlement races.
- [Cowling et al.](https://eprints.whiterose.ac.uk/id/eprint/75048/1/CowlingPowleyWhitehouse2012.pdf) motivate resampling compatible hands and sharing decisions across indistinguishable states. Verify the observation before intervening.
- [Bayes’ Bluff](https://arxiv.org/abs/1207.1411) motivates shrinking uncertain player histories toward a population prior.
- [Trading dialogue research](https://www.ros.hw.ac.uk/items/0a3b6cc4-a166-4b5f-8656-b576898683dc) motivates learning the value of negotiation choices. Score subsequent wins, including rejected offers and forgone purchases.

Focus the first learned intervention on confirmations with a rival at seven or more visible points. Predefine a low-dimensional ridge with regularization 16, cancellation threshold +0.025, one mean label per board, compare always cancel and the purchase rule. Use five chronological archive blocks of 40 and separate the general panel. Exploratory only. Replicate on new worlds before treating apparent gains as promising. Battery 38%.
