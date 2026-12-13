# Which development card should a seat play this turn?

A seat can have two good cards and only one chance to play one. This study separates three choices: playing now or delaying, ending the turn with a card still in hand, and choosing between two available cards. A victory-point card counts toward the owner's total automatically. The four playable action cards are the subject of the comparisons. [Official CATAN rules FAQ](https://www.catan.com/faq/catan)

| Card | What can justify spending it? | What can justify waiting? |
| --- | --- | --- |
| Knight | Take a winning Largest Army, defend it from a rival who could pass, or unblock substantial production before rolling. | Moving the robber might release a rival’s city. A steal from seven cards can also trigger a four-card discard if the roll is seven. |
| Road Building | Take a winning Longest Road or reach a contested settlement site the seat can use. | On its own turn the seat can roll first and still place the roads. New production and a seven can change which expansion is best. |
| Year of Plenty | Two specific cards fund a point immediately, directly or through a port. | The dice or an ordinary exchange might fund the same build while preserving the card. |
| Monopoly | A plausible haul pays for a point or removes the resource a rival needs to finish. Count useful exports at the seat’s own rates. | Opponents may have spent the target resource; the seat may already be able to fund the intended build. |

## The two changes we tested

The timing candidate considers rolling before spending a nonwinning Road Building. For Knights it considers the same delay specifically at the discard limit, comparing the cost of a possible seven against restored own production on the upcoming roll. This estimate assumes an available steal and uses card counts as a proxy for value. At eight or nine points on a ten-point table the candidate preserves the incumbent’s award timing.

The resource-card candidate compares what the seat can fund before and after Year of Plenty or Monopoly. Surplus from two different resources can pay for two missing cards. A legal Plenty draw also reduces what the bank has left to import. Tests include a seat on nine points with four wood, one brick, two wheat, one ore and a brick port: taking one more brick lets it trade both wood and brick for the two ore it needs. Give it a second brick to start with and the city is already funded.

## Reproduce

After setup, run in the project directory:

```sh
export PYTHONHASHSEED=0 PYTHONPATH=.upstream/catanatron
.venv/bin/python -m evaluations.eval_card_timing --mode plays --start 872000
.venv/bin/python -m evaluations.eval_card_timing --mode held --start 873000
.venv/bin/python -m evaluations.eval_card_timing --mode competing --start 874000
.venv/bin/python -m evaluations.eval_card_timing --example --worlds 96
.venv/bin/python -m evaluations.eval_midgame_gate --candidate 8a582fe --module card_timing --references v_16 v_17 --start 871000
.venv/bin/python -m evaluations.eval_midgame_gate --candidate 1d8add3 --module card_port_candidate --references v_16 v_17 --start 875000
```

Each timing study plays 48 new v_17 games and samples at most one turn per board per comparison category. From each turn the options play out on six matched futures with sampled hidden information. For a pre-roll play the alternative is rolling first. For a post-roll play it is the bot’s preferred legal decision with that card type temporarily removed; it can reconsider later the same turn. For a held card it is playing the card instead of ending the turn. The competing-card study forces the other available type for that decision. Card targets come from the bot’s existing policy. Each whole-game test uses three opponent lineups and rotates seats over 360 fresh boards.

To play a turn where both resource cards are ready, run `./practice-turn.sh --example cards --seed 42` with the local server running. [Development strategy](../bots/development.py) · [Timing candidate](../bots/card_timing.py) · [Replay evaluator](../evaluations/eval_card_timing.py)

## A playable choice at four points

On board 874027, move 264, the seat has seven wood, one brick, one sheep, two wheat and no ore. It has no open settlement site and no port. On the recorded line, Year of Plenty takes brick and ore. The new brick lets the bot build the road from node 7 to 24 and immediately settle at 24. The ore stays in hand. It could also play Monopoly for sheep, or exchange four wood for brick and keep the option to play either card later.

| First move | Wins in 96 fresh futures |
| --- | ---: |
| Year of Plenty, taking brick and ore | 71 |
| Monopoly, calling sheep | 59 |
| Trade four wood for brick | 54 |

Each move uses the same future dice and sampled hidden holdings. All subsequent decisions use frozen v_17. These numbers answer a question about one turn; they do not rank Plenty above Monopoly across the game.

## What changed outcomes?

Across 144 source games the evaluator sampled 243 comparisons and completed 2,916 continuations. Some turns allowed several card pairings. The categories use different sets of boards, so their win totals cannot be used to rank the cards.

| Choice sampled | Boards | Play now | Alternative |
| --- | ---: | ---: | ---: |
| v_17 played Road Building after rolling | 23 | 29/138 | 23/138 delaying |
| v_17 played Monopoly after rolling | 23 | 50/138 | 54/138 delaying |
| v_17 played Plenty after rolling | 28 | 43/168 | 46/168 delaying |
| v_17 played a Knight after rolling | 42 | 56/252 | 61/252 delaying |
| v_17 ended with a playable Knight | 23 | 56/138 | 51/138 holding |
| v_17 ended with a playable Monopoly | 19 | 30/114 | 32/114 holding |
| v_17 ended with playable Road Building | 11 | 13/66 | 13/66 holding |
| v_17 ended with playable Plenty | 1 | 0/6 | 0/6 holding |

In the separate pre-roll comparison, only seven boards had a sampled Knight decision the timing candidate changed (12 wins out of 42 for each first move). Four had a changed Road Building decision (16/24 playing first, 17/24 rolling first). In whole games, the candidate and v_17 had identical win/loss outcomes on all 360 boards, with 108 wins each. All 1,080 games completed, with candidate decision time at most 16.4 ms at the 95th percentile. The post-roll Road Building advantage is exploratory; its paired 95% board interval runs from zero to +8.7 percentage points.

The separate port-aware resource-card candidate won 96/360 whole games versus 98/360 for v_17 (paired difference −0.56 percentage points; 95% board interval −1.94 to +0.83). All 1,080 games completed; the candidate’s 95th-percentile decision took at most 14.1 ms. Both candidate policies remain experimental. v_17 is still the recommended practice opponent.
