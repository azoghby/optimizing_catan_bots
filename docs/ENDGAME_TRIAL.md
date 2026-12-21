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

The defensive estimate uses one roll, a rounded hand estimate, and a bounded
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
