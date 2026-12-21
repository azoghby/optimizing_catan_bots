# V23 trade review

The four opt-in policies live in `bots.v23`. Use `TradeNormal` or `TradeExpert` for the main candidate. The `InvestmentNormal` and `InvestmentExpert` variants give future production more weight. Published policies and offline saves are unchanged.

## Decision logic

Use the existing negotiation engine to price resources, compare offers and check whether an offer could be confirmed before broadcasting. When it prices an acceptance, counter or confirmation, compare each seat's affordable purchases with the option of keeping its hand. Charge for giving up an affordable purchase, crossing the discard threshold while waiting, and helping the active player score before we can act. A credible purchase of our own offsets some of the cost. These are adjustments in the existing offer scoring units. They are heuristic, not calibrated win probabilities.

- Count available pieces, settlement sites, ports, bank inventory and the development deck's availability. Compare single purchases, paired upgrades, road plus settlement and award plus city. Longest Road uses a bounded search of up to three edges. An unproductive road has much less weight than an award.
- Evaluate the rival's gain across public hand estimates compatible with their payment. A counter that asks for a brick back can remove a previously affordable road capture. No compatible samples means no new rival penalty. Existing trade defenses still apply.
- Enable the project's previously experimental combined-award and Monopoly checks during negotiation. These use unseen card counts, public purchases and development plays. They do not read the opponent's hidden cards. An unusual offer is evidence, never an automatic ban.
- The optional investment variant can reduce the acting seat's own cost when a quiet deal improves a plan one card away or its expected purchase prospects over four rolls. This assumes unchanged production and ports, and does not model intervening steals, changing bank stock or site competition. It cannot reduce the separate rival penalty.

## Evaluation

Each four-player game has two candidate seats and two current Normal seats. They play independently. The second game on each board swaps the assignments and uses the same dice stream. This tests adoption in a mixed population. The numbers do not predict an individual bot's winning percentage against people.

| Candidate | Boards | Candidate wins | Candidate sweeps | Split | Normal sweeps | Two-sided sign test |
|---|---:|---:|---:|---:|---:|---:|
| V23 initial | 96 | 99/192 | 19 | 61 | 16 | .736 |
| V23 fresh | 160 | 180/320 | 42 | 96 | 22 | .017 |
| V23 combined | 256 | 279/512 | 61 | 157 | 38 | .027 |
| Investment on initial boards | 96 | 100/192 | 19 | 62 | 15 | .608 |

The sign test treats the board as the independent unit and conditions on unsplit boards. The initial and fresh sets are disjoint. The investment variant reused the initial boards. Its one extra win there does not justify replacing the main candidate. Expert passed replay checks and a game smoke test, but did not run the seat-swapped league.

Across the 512 V23 games, candidate seats confirmed 5,283 outgoing deals, of which 2,326 (44.0%) were associated with a same-turn purchase that would have left a negative resource count without the exchange. Current Normal confirmed 5,571 and had 2,357 (42.3%) such cases. Per roll the rates were 14.75% and 14.99% respectively. This accounting proxy holds later actions fixed. It can miss temporary shortages, alternative builds and longer-term value. The win result cannot be attributed solely to better conversion.

## Saved decisions

The main candidate changed 16 of 493 bot responses and confirmations replayed independently from four completed local games. Each replay keeps the original history. The baseline is current code, which already differs from some historical decisions. Fast saves use the current Normal policy.

Both candidates declined the four-wood Monopoly counter that current Normal still proposes. On White's final wood request, current Normal and Expert already ask for a brick back. V23 retains that defense. On White's earlier two-wood request, V23 demands two brick, leaving White short of the second paid road.

Three confirmations changed to cancellations. Across 24 paired continuations per position, keeping the original deal won 31 of 72 runs for the deciding player, versus 24 for cancellation. The three positions contributed 7 vs 3, 12 vs 10, and 12 vs 11 wins. These are selected positions, not independent new games. Each pair holds actual hands fixed, reshuffles the remaining deck identically and uses matched dice. All future seats use Normal. The investment variant restored the first deal. No private saves or raw game logs are included.

## Reproduce

Run in the project virtual environment with these environment variables.

```sh
export PYTHONHASHSEED=0 PYTHONPATH="$PWD:$PWD/.upstream/catanatron"
python -m unittest tests.test_v23 tests.test_trades tests.test_endgame
python -m evaluations.v23_trades --boards 96 > pilot.jsonl
python -m evaluations.v23_trades --boards 160 --start 73200000 > fresh.jsonl
python -m evaluations.v23_trades --report pilot.jsonl fresh.jsonl
python -m evaluations.v23_trades --invest --boards 96 > invest.jsonl
python -m evaluations.v23_trades --report invest.jsonl
```

For a local save, pass `--replay SAVE.json` to compare individual bot decisions. For a changed choice, use `--fork SAVE.json:MOVE --boards 24 --start 73100000` with the one-based move index. Multiple forks can be supplied together.
