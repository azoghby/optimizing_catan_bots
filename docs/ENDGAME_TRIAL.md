# Endgame practice trial

TrialNormal and TrialExpert are opt-in evaluation policies. The browser menu and
saved modes still use Normal and Expert.

## Decisions under test

- Before ending a turn with Longest Road, estimate whether a rival can pay for
  up to three roads and win with hidden points or a single Knight. Search actual
  edges, including connections and blocked intersections. Test whether a legal
  extension can preserve the award on a tie. Replan after each port payment.
- Price the same combinations when responding to a trade. A development card
  bought this turn cannot supply a playable Knight. For robber decisions, add
  the verified road cost to the existing sampled race simulation.
- Discount a large resource payment when the seller has a competitive bank rate
  and could play Monopoly. This is a heuristic loss estimate, not a refusal
  rule. The model considers public card counts, played cards, the bank and ports.

The first defensive estimate used one roll, a rounded hand estimate, and a bounded
search of 240 board expansions. It can miss longer routes, intermediate trades
and other players' turns. It doesn't assume a rival can play Road Building and
a Knight together. A search miss is not proof that a road is safe.

## Reproduction

Run with the project Python environment and Catanatron import path configured.
Each board is played twice, swapping which two colors use the candidate.
A 1 denotes a trial win and a 0 denotes a baseline win. Count boards as the
independent units. Expert has a wall-clock budget, so load can affect choices.

```sh
python -m unittest tests.test_endgame
python -m evaluations.endgame_pairs --start 62200000 --boards 256 --workers 7
python -m evaluations.endgame_pairs --start 62200000 --boards 8 --workers 3 --expert
```

## Results

An initial 128-board Normal development run gave 127 trial wins in 256 games.
After increasing the evidence required for expensive defenses far from victory,
the fresh 256-board run gave 261 trial wins in 512 games. The trial swept 9
boards, split 243, and lost both games on 4. Only 13 boards separated the
policies on wins. The two-sided exact sign test on those boards gives p = 0.27.
The eight-board Expert smoke test split 8 wins each. Neither result establishes
a reliable advantage. Keep both variants experimental.


## Follow-up on protecting Longest Road

The isolated road policy now samples plausible hands from the acting seat’s
public observations. It falls back to rounded holdings if no samples exist.
For each roll, it checks whether an opponent can fund the attack before
an extension and afford another road afterward. Spending on a defense
can return a missing resource to the bank. The second calculation accounts
for that change. It conservatively assumes there is space for another road
when the attacker has enough pieces left.

The policy considers a defense only after the existing planner settles on
ending the turn. An intermediate pass can still become a build. Seed
62500195 exposed this distinction. The broader trial also includes the
trade and robber changes. Offline Normal now uses only the isolated road defense. Expert and the broader experimental policies remain unchanged.

The initial isolated version, before moving the check after final planning,
won 382 of 768 Normal games on 384 paired boards starting at 62300000.
It swept two boards, lost both games on four, and split 378. An eight-board
Expert check starting at 62400000 gave it six of 16 games. These are
development results. Counting wins by policy in a four-player game can
reward a change that only swaps which rival wins.

### Individual decisions

Run from the repository root with the project environment and PYTHONPATH
configured. The first command tests the final Normal guard against three
unchanged seats. The second runs the two-versus-two comparison with the
current guard. Omit --guard for the broader experimental policy.

```sh
PYTHONHASHSEED=0 python -m evaluations.road_decisions --start 62500000 --boards 512 --workers 7
PYTHONHASHSEED=0 python -m evaluations.endgame_pairs --guard --start 62300000 --boards 384 --workers 7
```

Observe the baseline and the proposed defense at each pass. Until the first
change, all four seats play the baseline game. Replay each affected seat from
the original seed with only that seat using the guard. Check that the proposed
action occurs at the expected index. Score a gain or loss only when that seat’s
own win changes. Multiple seats on one board are correlated.

### Release decision

On boards 62500000–62500511 the final Normal guard changed 40 seats,
gaining nine wins and losing one. An independent repeat with
`--start 62700000` changed another 40 seats, gaining four wins and losing
three. Across all 4,096 seat comparisons the net change was nine wins
(+0.22 percentage points). Of 54 changes starting with a direct road,
nine gained a win and one lost a win. The 26 starting with a maritime
trade gained four and lost three. These splits are descriptive. The
repeat was close and the small number of changed winners makes the
effect size uncertain. Self-play does not estimate the human win rate.

Release the final pass check in offline Normal only. All 17 changed
own-win results were reproduced with the browser archive's baseline
and amended policy in Python. Expert needs a separate evaluation.
Trade response, Monopoly and robber experiments stay disabled.

### Saved-game check

The recorded three roads plus a Knight took Red from six to ten. A port
trade followed by one White road kept the award on a tie, leaving Red at
eight after the recorded actions. In 128 seeded continuations from there,
Normal bots controlling all four seats still gave Red 128 wins. Red had
Road Building available on the next turn. The bot saw only public information
when choosing its defense. This replay illustrates a limitation of one-turn
defense. The continuations share a single position and hidden cards, so they
cannot measure strength across boards. The private save is excluded.
