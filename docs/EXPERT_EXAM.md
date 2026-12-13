# Decisions from two recorded Catan games

The offline exam reconstructs all 19 hexes, all nine harbors, the seating order, and every opening settlement and road in each recording. For every pick the bot sees the actual moves leading up to it. Once the bot answers, the exam executes the human move so that a first-pick disagreement cannot distort the next question. Catanatron checks legality. No footage, captions, or downloads are needed to run it.

## Frozen policy results

| Film | Settlement intersections matched | Starting road edges matched |
| --- | ---: | ---: |
| 2025 World Championship final, previously studied | 4/8 | 2/8 |
| Sheep-port game, whole video held out from v_11 strategy development | 3/8 | 4/8 |

Each row covers four seats. Exact agreement measures imitation on these two boards. It gives equal weight to a sensible adjacent road and a costly strategic error. Some human choices also reflect the creator's goals for that game. These are small, dependent samples. The reference policy is Git tag `v_11` at `b7afc4e`. Keep these recordings as regression examples once their results influence development. Reserve further whole games to estimate generalization.

### World final

On the final pick, Kohulan paired a productive inland start with **6 wood / 2 brick on the ore port**. DandyDrew, analyzing the game as a commentator, preferred **8 sheep / 4 sheep on the generic port**. The bot picked **9 wood / 11 wood / 3 brick inland**. Distinguishing the champion's action, the commentator's preference and the bot's choice gives three testable alternatives. Their values depend on what the first settlement produces, which trades the opponents will make and how often each port can actually convert a surplus. [DandyDrew's placement analysis, 9:20–12:18](https://www.youtube.com/watch?v=FL58dDpb4As&t=560s)

### Sheep-port game

Drew, playing Orange, picked **8 sheep / 5 brick / 4 sheep** second overall. The bot chose **8 wood / 5 wood / 10 brick**. Drew described the sheep setup as a risk he was interested in playing. After the four intervening placements, the 2:1 sheep port was still free. He took **9 wood / 10 sheep** there. Given his recorded first settlement, the bot preferred **11 wheat / 10 brick / 9 wood** inland. In a separate replay, all four intervening picks and roads were chosen by v_11 rivals after Drew's actual first house and road. They also left the sheep port free. On this board the rival forecast left the port open, while v_11 valued an inland intersection more highly on the return. First-pick evaluation would also need the probability that another seat takes or blocks it. [Recorded opening discussion](https://www.youtube.com/watch?v=ixsizoty5cE&t=84s)

By Orange's second turn, six public rolls and one paid road had left him with **one wood and five sheep**. His port was active. The exam reconstructs that history and asserts his hand before and after the exchange. [Trade sequence, 7:13 onward](https://www.youtube.com/watch?v=ixsizoty5cE&t=433s)

| Decision from this position | DandyDrew | Frozen v_11 |
| --- | --- | --- |
| Open negotiations | Offers wood for wheat, then sheep for wheat | Offers two sheep for one wood plus one wheat |
| Red counters with one sheep for Orange's only wood | Accepts, leaving six sheep | Cancels |
| After executing the human's deal | Eventually exchanges two sheep for one ore | Ends the turn and keeps all six sheep |

The first comparison runs through the normal bot entry point. The second forces the recorded counteroffer. The third forces the confirmed deal. Colonist allowed a further domestic offer before the maritime exchange. The engine resolves responses sequentially and caps bot offers, so timing and available negotiations differ. Red's earlier unsuccessful wildcard offer cannot be represented exactly. It moved no cards.

At 9:26 Drew prioritizes a first city to increase the volume of cards feeding his port economy. At 9:55 he offers one sheep for wheat. At 10:04 he instead ports four sheep for one wheat and one ore. This leaves one sheep, two wheat and three ore. **Given the decision to upgrade, v_11 and Drew both choose the 4/5/8 site.** The normal Python city-site scores are 21.442 for 4/5/8 versus 21.325 for the coastal 9/10. The exam reconstructs all then-visible buildings, roads, the robber and the player's own hand from the frame. This tests the upgrade location. The trade-versus-build timing remains unscored because the earlier negotiation history affects it. [First city, including maritime exchange](https://www.youtube.com/watch?v=ixsizoty5cE&t=595s)

At 13:55, planning during Blue’s turn, he weighs a road toward a generic port against a road toward 9/12. He favors the latter and points out that the port route would also announce him as the Longest Road holder. At 14:22 he shifts attention from Blue to Black's production while still wanting wheat trades. These later road and targeting decisions have no bot agreement score. [Road direction and threat reassessment](https://www.youtube.com/watch?v=ixsizoty5cE&t=835s)

Later, Drew described a settlement to reach six points, eight points with Longest Road, then a Knight to contest Largest Army. This is a qualitative example of keeping two award paths open. The exam does not score the bot against this commentary because the complete intervening trade and card history has not been reconstructed. [Endgame planning, 16:25](https://www.youtube.com/watch?v=ixsizoty5cE&t=985s)

## Frozen continuation results

All 768 World Championship continuations reached a winner. Every row follows the same champion seat and the same first seven settlements and roads across 256 paired futures.

| Final settlement forced | Champion seat wins | Win rate |
| --- | ---: | ---: |
| Champion's 6 wood / 2 brick, ore port | 74/256 | 28.9% |
| Drew's 8 sheep / 4 sheep, generic port | 13/256 | 5.1% |
| v_11's 9 wood / 3 brick / 11 wood inland | 72/256 | 28.1% |

The champion's pick gained 23.8 percentage points over Drew's suggestion (paired 95% interval +17.6 to +30.1). The inland site gained 23.0 points over Drew's suggestion (+16.9 to +29.2). Champion versus inland differed by only +0.8 points (−6.8 to +8.4). The large coastal difference applies to this island, seat and four v_11 policies. Human trading, robber targeting and later expansion could change its value. The intervals use the standard error of per-seed win-indicator differences and describe future dice and deck variation on this one position.

All 480 continuations from the sheep-port counteroffer reached a winner. Compare the same Orange seat across 160 matched future seeds. These percentages and Wilson 95% intervals are per action on this one board.

| Action forced before v_11 takes over | Orange wins | Win rate | 95% interval |
| --- | ---: | ---: | ---: |
| Decline Red's counter | 15/160 | 9.4% | 5.8–14.9% |
| Accept, then let the bot play | 19/160 | 11.9% | 7.7–17.8% |
| Accept and port two sheep for ore immediately | 9/160 | 5.6% | 3.0–10.3% |

The immediate ore purchase had the lowest observed win rate in v_11 self-play. Human opponents could price the next domestic trade differently. These one-position results were collected after strategy freeze and were excluded from tuning.

## Reproduce

From the project root after setup, run the recorded decisions or add paired rollouts.

```sh
PYTHONHASHSEED=0 PYTHONPATH="$PWD/.upstream/catanatron" .venv/bin/python -m evaluations.eval_expert_exam
PYTHONHASHSEED=0 PYTHONPATH="$PWD/.upstream/catanatron" .venv/bin/python -m evaluations.eval_expert_exam --world-continuations 256 --continuations 160 --workers 3
```

Use `--policy working` to compare the current Python files. Each rollout uses frozen v_11 for all four seats by default. For the final, the branches share the recorded first seven settlements and roads. The two coastal picks and the bot's inland pick each receive the bot's chosen road. For the sheep-port game, start at the same counteroffer and compare declining, accepting, and accepting followed immediately by the recorded maritime trade. Every simulated branch shares the same starting chance seed as its counterpart. Outcomes may consume random draws in different orders as play diverges. No development cards had been bought in either starting position, so the entire development deck can be reshuffled without changing public knowledge.
