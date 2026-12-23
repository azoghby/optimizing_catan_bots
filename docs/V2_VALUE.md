# Auction V2 position evaluation and search

**Keep the existing V22 winner estimator for the search experiment.** Fitting the same features to a mixture of historical simulations and public OpenHex games reduced held-out predictive quality. Auction's default policy and the offline game remain unchanged. The win-rate question needs paired full games against Auction.

## What the bot can learn

[Szita, Chaslot and Spronck](https://spronck.net/pubs/ACG12Szita.pdf) studied multiplayer Monte Carlo play with domain knowledge in Catan. [POMCP with Human Preferences in Settlers of Catan](https://ojs.aaai.org/index.php/AIIDE/article/download/13014/12862) describes search with uncertain hands. Our experiment compares a small set of first moves in common sampled worlds. Each simulated player uses their own sampled hand and the visible position. No policy receives the live deck order or a real opponent's private cards.

Auction currently scores a simulated position as the hero's points and economic bonuses minus the highest rival score. In `evaluations.goal_v2value`, the hero gets the [V22 estimate](V22_VALUE.md) of their probability of winning against the full table, transformed to match the simulator's +10 win and −10 loss. Four root worlds and Auction's seed schedule stay fixed. Each branch continues through two more turns by the hero, up from one. A partial world contributes no comparisons. Auction's selection rule and its proposal and acceptance policies stay fixed. The candidate inherits its limited decision window of four to eight points, once after rolling, with at most two alternatives. The search cannot correct an action it never considers.

## Fitting and testing

The simulation cache contains 2,637 complete archive games, 27,726 turn-end snapshots and one rotating private observer. A fixed seed hash selects the training, validation or test split. The public replay sample contains the [97 complete games featuring four leading bots](OPENHEX_COMPETITION.md#sample), including losses, and 4,268 turn-end snapshots. Each board's SHA-256 digest determines its fold. The game winner is a training label only. For public snapshots, the reconstruction uses board changes, visible scores, card totals, played Knights and resource-flow counts. We ignore development purchases' identities, the kind of resource stolen and all private features. Replays contribute all four seats regardless of which one was a leader.

The new conditional logistic fit uses the 82 original seat features with ridge penalty 10. Each of 2,126 simulated training games has one unit of total weight. Each of 53 elite games has two, about 5% of the total training weight. A first experiment with 48 extra interactions, including award defense, project affordability and diminishing returns, worsened elite validation log loss to 1.1043. The simpler fit reached 1.0843. The validation experiments also varied regularization and domain weight, so only the held-out data can check generalization. The V22 reference used the same archive split and ridge penalty 2. These historical folds have been used in earlier research, so a fresh board comparison is still necessary.

Lower multiclass log loss is better. The last column gives the paired 95% bootstrap interval for V22 loss minus mixed-model loss, resampling whole games 5,000 times. V20 here means the public winner predictor, a different metric from Auction's search score.

| Split | Games | Positions | V20 public | V22 | Mixed | Mixed gain over V22 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Archive validation | 250 | 2,609 | 0.9117 | 0.9113 | 0.9134 | −0.0089 to +0.0050 |
| Elite validation | 23 | 949 | 1.0982 | 1.0892 | 1.0843 | −0.0190 to +0.0301 |
| Archive test | 261 | 2,726 | 1.0270 | 1.0115 | 1.0207 | −0.0162 to −0.0022 |
| Elite test | 21 | 944 | 1.2859 | 1.2710 | 1.2939 | −0.0486 to +0.0042 |

The mixed fit has a measurable archive regression. Its loss on elite test games is also higher, with too little evidence for a firm conclusion. The fit changes two factors together, domain mix and regularization, so the result cannot isolate either cause. Both V22 and the new fit remain vulnerable to changes in opponent style. The elite evaluation also lacks the hero's own hand information that the search normally has.

## Decisions and latency

The probe selects one eligible post-roll decision per historical board, with a minimum score between four and seven determined by the seed. It compares the same actions before Auction's offer override. On 100 validation forks all five arms completed all four paired worlds. These times cover the comparisons only, in milliseconds on the shared research host.

| Leaf and depth | Different from Auction | Median | p95 | Max |
| --- | ---: | ---: | ---: | ---: |
| Auction, one round | 0 | 45.2 | 75.4 | 94.6 |
| Auction, two rounds | 5 | 67.8 | 112.4 | 136.4 |
| V22, one round | 7 | 46.0 | 75.5 | 100.5 |
| Mixed, two rounds | 11 | 68.6 | 109.9 | 177.3 |
| V22, two rounds | 11 | 70.7 | 109.0 | 254.0 |

## Alternative moves played through to a winner

Of the 261 archive test boards, 244 supplied an eligible fork. At 42 forks, at least two of the five policies chose different moves. The probe paired every distinct selected move on 16 fresh sampled worlds per disagreement, with identical dice streams and rival style assignments within the pair. This yielded 672 sampled worlds and 1,360 completed continuations. All other forks contribute exactly zero difference. Each board has equal weight. The interval resamples boards 5,000 times and describes this historical sample under the continuation policy.

| Candidate | Changes vs Auction | Extra wins | Difference across 244 forks, pp | 95% interval, pp |
| --- | ---: | ---: | ---: | ---: |
| Auction, two rounds | 17 | −6 | −0.154 | −0.743 to +0.333 |
| V22, one round | 21 | −14 | −0.359 | −1.127 to +0.435 |
| Mixed, two rounds | 22 | −10 | −0.256 | −0.999 to +0.512 |
| V22, two rounds | 22 | −25 | −0.640 | −1.332 to −0.026 |

The largest decline was the two-round V22 search. Six changed boards gained wins, 13 lost wins and three broke even. The unadjusted interval narrowly excludes zero across four comparisons. These results warrant caution. They evaluate one decision followed by the older BotPlayer policy with randomized trading styles. Future Auction offers, live rival responses and further search decisions could change the result. None of the four alternative searches earned promotion here.

At 11 of the 22 changed decisions, two-round V22 replaced an Auction offer. Those forks cost eight net wins. At seed 565317 the hand contained one brick, two sheep, one wheat and four ore. A development draw displaced the offer and lost six wins in 16 continuations. At seed 571090, a bank trade displaced an end-turn action on eight points and lost seven in 16. These are examples selected after observing the outcomes. An actual Auction bid can override an intended offer, bank exchange or pass. A useful follow-up is to compare final routed actions in the reference engine and retain the same pricing policy in both branches.

## A second variant for rare events

In [game 22](https://openhex.io/games/748a56c8ec264b2e), a retrospective public-only V22 estimate gave White 84% at the end of turn 55. White had 12 resources, rolled a seven, discarded six and lost another card on the next player's seven. Four ordinary samples miss a seven on a given roll about 48% of the time. In [game 24](https://openhex.io/games/b2758fa9e9094621), the same diagnostic gave Orange 36% just before the final turn. Orange had six public points, two development cards and 13 resources. A pre-roll Knight took Army and a settlement completed the win. The estimates illustrate uncertainty and are retrospective observations. Neither identifies a specific missed win by Auction.

`evaluations.goal_v2stratified` uses six equiprobable groups of ordered dice pairs, one containing all sevens. Independent permutations assign a group to each world for the next rival's roll and for the hero's next roll. Sampling simulator seeds conditional on these assignments preserves the usual roll distribution across batches. The bot looks only at hypothetical rolls. It discards incomplete batches and tests for an immediate Army win or Army plus an affordable city or settlement during rollouts. This changes sample count, distribution and tactics together. Separate comparisons are needed to isolate the causes of any gain.

An initial version also searched up to 1,000 edge sets per late-game road race inside the rollout. That brought the p95 comparison to 549 ms and hit one 1.25 s deadline on 100 validation forks. Limiting the extra work to Army checks brought the p95 to 238 ms with all six worlds complete at every fork. The retry used the same boards. Median comparison times in the retry were 57 ms for Auction, 86 ms for four ordinary V22 worlds, 127 ms for six ordinary worlds, 129 ms for six stratified worlds and 131 ms with the Army checks. Stratification changed 11 moves relative to six ordinary worlds, and the extra Army check changed none in this sample. Its effect in constructed tactical situations is covered in tests.

The additional validation probe found eligible forks in 228 of 250 games. Its five policies disagreed at 43 forks. Eight fresh worlds per disagreement led to 344 paired worlds and 696 completed continuations. Four ordinary V22 worlds returned −0.548 percentage points against Auction [−1.425, +0.274], six ordinary worlds −0.658 [−1.535, +0.111], and six stratified worlds −0.219 [−0.932, +0.493] with or without Army checks. All six-world comparisons completed within budget. Median, p95 and maximum comparison times for the final arm were 136, 221 and 361 ms. None of the search arms demonstrated an improvement over Auction. The 696 validation continuations and the earlier 1,360 test continuations form separate studies and should stay separate from full OpenHex matches.

## Reproduce

Use the [patched engine environment](OPENHEX_RESULTS.md#reproduce-and-resume), the historical `.local/v22-value.gz` archive extracted by [the V22 trainer](V22_VALUE.md#reproduction), and the [fixed leader replays](OPENHEX_COMPETITION.md#reproduce). Preserve the downloaded manifest as `.local/openhex/competition/manifest25.json`. The first fit command runs validation. The second also scores the test folds and writes the experimental weights under `evaluations/`.

```sh
python -m unittest tests.test_v2value tests.test_v22_value tests.test_goal_fastsearch
python -m evaluations.v2value_fit
python -m evaluations.v2value_fit --test
python -m evaluations.v2value_probe --limit 100
python -m evaluations.v2value_probe --balanced --limit 100
python -m evaluations.v2value_probe --balanced --limit 250 --continuations 8
python -m evaluations.v2value_probe --split test --limit 261 --continuations 16
```
