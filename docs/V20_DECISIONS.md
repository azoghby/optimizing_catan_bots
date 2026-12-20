# V20 decision experiments

## Research and approach

The previous [self-play cycle](V20_CYCLES.md) found that extra search rarely changed the winner. The next question was whether the search could recognize a good position when it found one.

[Catanatron’s strategy notes](https://github.com/bcollazo/catanatron/blob/main/documentation/advanced/making-catanatron-stronger.md) recommend refining position evaluation. The small head-to-head matches there do not establish the best strategy in a four-player game. [Szita, Chaslot and Spronck](https://spronck.net/pubs/ACG12Szita.pdf) found seating effects that varied by strategy. Each test here pairs boards, seats, opponent styles and dice, then rotates seats. [Dobre’s thesis, chapter 6](https://era.ed.ac.uk/bitstream/handle/1842/35534/Dobre2019.pdf?isAllowed=y&sequence=1) motivates a separate experiment with simulated opponent choices conditioned on available actions.

## Training and decision rules

We replayed archived simulator games, taking one end-of-turn snapshot per round starting at four points. The original seed determines the sampled seat offset and data partition. All snapshots of a game together receive one unit of training weight. The model scores four seats together using regularized conditional logistic regression. It learns separate early and late effects for production, development cards, score, ports, road progress, open expansion sites and turn order.

The training set had 2,126 games, validation had 250 and testing had 261. Training excluded local human saves. Previously developed policies have studied this archive, so strategic comparisons use new seeds. Prediction results below refer to an archived game's eventual winner. The baseline is V20's original position score with a temperature fitted on training games. Lower log loss is better.

| Inputs | Test snapshots | Winner accuracy, baseline | Winner accuracy, learned | Baseline log loss | Learned log loss |
| --- | ---: | ---: | ---: | ---: | ---: |
| Simulated full position | 2,878 | 49.85% | 54.52% | 1.165 | 1.037 |
| Public model on visible-score subset | 2,726 | 50.23% | 55.72% | 1.158 | 1.027 |

The baseline uses full positions for both rows. The public model uses visible points and hand sizes. The two rows start at different times if a player has hidden points. Resampling whole test games 2,000 times gave 95% bootstrap intervals for log loss reduction of 0.088–0.165 and 0.090–0.171 respectively. Neither result establishes a higher win rate.

- **20.6** uses the full model only at the end of simulated branches. Opponent hands and cards are sampled first. Terminal wins and losses remain exact. The bot requires a majority of paired improvements and a mean advantage over one standard error plus two percentage points.
- **20.7** estimates relative rival strength from public information when moving the robber. It adjusts production denial and theft priorities while retaining immediate finish defenses. It never receives opponents' private card identities as model inputs.
- **20.8** compares feasible retained hands when another player rolled seven. It weights build opportunities by dice probabilities and port rates. It assumes no future tile is blocked and sufficient bank inventory. It preserves the parent decision on the bot's own seven, large search spaces or marginal changes.
- **20.9** combines 20.7 and 20.8 on separate decision types.
- **20.10** samples simulated opponent action families from historical frequencies in comparable legal choice sets. It leaves the acting seat's search intact and uses a separate random stream from dice.

## Reproduction

Use the project environment and the simulator archive described in [the previous cycle](V20_CYCLES.md). The following commands rebuild the two datasets, print the fitted coefficients and reconstruct the opponent action counts.

```sh
export PYTHONHASHSEED=0
export PYTHONPATH="$PWD/.upstream/catanatron"
python -m evaluations.v20_value
python -m evaluations.v20_value_fit
python -m evaluations.v20_value --public
python -m evaluations.v20_value_fit --public
python -m evaluations.v20_rollout
```

These examples use fresh blocks. Each of the three standard lineups gets equal representation. The Fast-only table has three Fast 20.5 opponents. Preserve any earlier evaluation blocks so the seed reservation check can detect accidental reuse.

```sh
python -m evaluations.v20_cycle --start 27000000 --boards 384 optimized pressure
python -m evaluations.v20_cycle --start 27100000 --boards 192 --fast-table optimized pressure
python -m evaluations.v20_report 27000000 27100000
python -m evaluations.v20_cycle --start 27200000 --boards 192 expert value rollout
python -m evaluations.v20_cycle --start 27300000 --boards 240 optimized discard both
```

A first divergence identifies where two trajectories separated. It cannot establish the cause of a win. The comparison records changes in whether the focal seat won. If two different opponents win, the result is a tie for that seat. Wall-clock budgets and machine load can affect Expert results. The directional sign test is an exploratory screen on discordant pairs. Pooling a winning pilot with its replication risks selection bias.

## Results and release

Fast 20.7 shipped with public robber targeting. Classic remains the default. Advanced and Expert retain their original base policy. Existing Fast saves use the new targeting for future turns. Only four-player games to ten points use the new behavior, starting when any seat has four visible points.

| First seed | Candidate | Paired boards | Parent wins | Candidate wins | Gained | Lost |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 26000000 | Expert value | 192 | 58 | 63 | 6 | 1 |
| 26400000 | Expert value repeat | 192 | 56 | 55 | 1 | 2 |
| 26100000 | Fast robber | 240 | 46 | 58 | 18 | 6 |
| 26300000 | Fast robber repeat | 384 | 117 | 127 | 17 | 7 |
| 26700000 | Fast robber against three Fast 20.5 seats | 192 | 49 | 51 | 8 | 6 |
| 26200000 | Fast discard | 240 | 71 | 75 | 7 | 3 |
| 26500000 | Fast robber and discard | 384 | 112 | 106 | 19 | 25 |
| 26800000 | Expert opponent simulation | 96 | 29 | 27 | 0 | 2 |

The two follow-up robber blocks produced 178 wins versus 166 in 576 games per policy. The new policy gained 25 wins and lost 13, improving the focal seat win rate by 2.08 percentage points. The exploratory one-sided paired sign test gives p = 0.0365. Of the 12 net gains, six came against trade styles, four against the mixed table and two against Fast 20.5. Results were tied against three Classic bots. The Fast-only comparison by itself is inconclusive. None of these trials measures play against humans.

The other policies remain experimental. The Expert opponent model used 64,421 routine action choices from the simulator training set. It changed only eight of 96 games. The combined Fast policy performed worse in its own block. Because the combined and standalone trials used different seeds, the difference cannot establish a harmful interaction.

The four candidates 20.6–20.9 completed four Chrome engine games. A separate release test finished 416 actions in Fast mode with networking disabled and restored the game after reloading. Private-card swap tests cover robber moves, discard decisions and sampled search scores.

### Opponent Knights and skipped blocks

Fast and its descendants update the odds that an opponent holds at least one
Knight. They wait until that player has publicly used a Knight at least once.
A completed turn with a blocked building and an unchanged development hand
multiplies those odds by 0.35 for four or more blocked production dots
(counting cities twice), or 0.75 otherwise. The cumulative multiplier bottoms
out at 0.20. A robber move invalidates the opportunity. Buying or playing a
development card clears the evidence. The estimator has no access to secret
card identities. It affects the value of denying production and competing
for Largest Army.

An initial rule that applied even before the player's first Knight hurt
predictions against opponents deliberately conserving Knights. The revised
rule was tested on 128 new boards with two Fast seats and two seats that hold
Knights below six visible points. On turns where the rule changed the
estimate, the mean squared error of the probability of holding any Knight
fell from 0.3480 to 0.1070 for Fast (263 observations) and from 0.2277 to
0.1002 for conserving seats (37 observations). The baseline uses the unseen
deck and public hand count. Turns from the same game are correlated, the
conserving sample is small, and this does not measure win rate or human play.

```sh
PYTHONHASHSEED=0 PYTHONPATH=.upstream/catanatron .venv/bin/python -m evaluations.eval_knight_inference --seed 30300000 --boards 128 --workers 7
```

### Hidden points and endgame robber decisions

After an eligible skipped Knight, V20 increases the estimated point share
of a held development hand. The discount applies only to the fraction of
unseen non-point cards that are Knights. Known card counts and the remaining
points to win bound the estimate. Rival totals cannot exceed available points
or leave more points in the undealt deck than there are cards in it.
The endgame simulation weights each complete
deal once by the product of the evidence for the hands containing Knights.
This keeps the same card from appearing in two seats and preserves the link
between held cards and the next purchase.

On 192 new seeded games, two Fast seats competed with two seats that held
all action cards until six visible points. Among completed turns with active
evidence, mean squared error for hidden point counts decreased from 0.3198
to 0.2354 for regular seats (303 turns) and from 0.9944 to 0.6153 for
conserving seats (46 turns). The revised mean estimate was low for regular
seats (0.94 versus 1.22) and high for conserving seats (1.26 versus 1.17).
Disabling the full Knight inference feature on the same positions changed
19 of 260 eligible robber actions (destination or victim). That comparison includes the original
Knight inference. It does not isolate the effect of the point adjustment.
These are repeated observations from simulated games, not a win-rate test.

```sh
PYTHONHASHSEED=0 PYTHONPATH=.upstream/catanatron .venv/bin/python -m evaluations.eval_blocked_points --boards 192 --seed 30600000 --workers 7
```

### Adaptive spending experiment

`bots.adaptive.Adaptive` is an opt-in Fast211 subclass. It uses current public
production, reachable building sites, visible Knights, the acting player's
reserve and the unseen card pool. When a development purchase is legal, it
can raise the score for a realistic army race, a point-rich deck or a lack
of expansion sites. It withholds that bonus if spending would delay a
nearby settlement or city with a plausible supply of the missing resource.
Paid roads lose priority if they would delay such a build or lead nowhere.
The existing road search protects verified one- and two-road award routes.
Setup, free road turns and positions within two points of winning keep the
existing policy.

A broader prototype changed trading priorities too. On 128 development
boards it won 27 times against 33 baseline wins. The narrower approach won
76 versus 74 on 256 new development boards. Neither pilot is included in
the held-out result below.

Each seed rotates the tested seat and replays the same opening against
three Fast211 opponents. After different actions the random sequences can
diverge. The paired bootstrap samples whole boards. Timing measures local
Python decisions during parallel play, not browser latency.

```sh
PYTHONHASHSEED=0 PYTHONPATH=.upstream/catanatron .venv/bin/python -m evaluations.eval_adaptive --seed 32200000 --boards 384 > .local/adaptive-final.jsonl
```

On the 384 held-out boards, Adaptive won 93 games and Fast won 91.
Actions diverged on 58 boards. Seven losses became wins and five wins
became losses. The win-rate difference was +0.52 percentage points with
a paired 95% interval from −1.30 to +2.34. Average time per decision
was 2.08 ms versus 2.06 ms. This is insufficient evidence to switch
the default. The largest group of first differences was buying a card
instead of making an offer (25 boards).
