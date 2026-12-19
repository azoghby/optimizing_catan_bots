# Comparing individual decisions

In the local browser build, finish a game and open **Game recap → Analysis**. Select **Simulate another site** for a settlement or city, or **Simulate building instead** for an end turn with a legal point build. A site with no alternative has no simulation button.

The engine reconstructs the position immediately before Red acted. The comparison uses the highest production alternative of the same type, breaking ties by node ID. When Red passed with both a city and a settlement available, it tries the city. It samples opponent hands and unseen development cards from the acting seat’s information. Both branches start with the same sample and receive the same dice by roll index. Fast 20.11 plays every subsequent decision. Eight pairs run until the end of the eighth roll’s turn or victory. Cards count production from rolls only. Points include Red’s hidden points. Each comparison is deterministic and leaves the save unchanged.

Follow-up play can differ from what a human would do. A player can build the same two sites in a different order or catch up on points later. Small short-run differences do not establish a blunder or a win probability.

## Full-game opening audit

These separate developer runs play each matched pair to victory, using Fast 20.11 with sampled opponent trade styles. One pair uses the same opponent styles, initial hidden allocation and dice sequence for each move. The exact two-sided sign test counts only pairs where the acting seat won on one branch.

On seed 30000000, the first player picked ore 4, ore 6 and brick 9. The other site offered wood 5, sheep 6 and wheat 9. The first 48 pairs produced 10 wins for Fast’s choice and 19 for the alternative. In 128 fresh pairs the counts were 23 and 40. Switching gained 32 wins and lost 15, with 81 unchanged outcomes for that player (two-sided p = 0.0186). That test concerns this one board and these simulated opponents.

A second screen covered seeds 30100000 through 30100071. Eight boards met the condition of replacing a first site with fewer than three resource types by a higher-production site with three types. With 12 pairs per eligible board, the alternative won more often on three boards and less often on five. The total was 28 wins for Fast and 23 for the alternative. The small samples within boards and shared positions limit generalization. Fast remains unchanged.

Run from the repository root after simulator setup.

```sh
export PYTHONHASHSEED=0 PYTHONPATH="$PWD/.upstream/catanatron:$PWD/.local/v18/deps"
.venv/bin/python -m evaluations.decision_audit --seed 30000000 --move 1 --worlds 48
.venv/bin/python -m evaluations.decision_audit --seed 30000000 --move 1 --worlds 128 --offset 48
.venv/bin/python -m evaluations.decision_series --start 30100000 --boards 72 --worlds 12
```
