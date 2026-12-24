# Replay a decision without looking ahead

[The local reconstruction module](../evaluations/r_position.py) can fork a completed four-player game immediately after a production event. Use these forks to understand a decision and test its execution. The positions were selected from earlier games, and opponents in the continuation are local stand-ins. A collection of continuations from one board does not estimate general playing strength.

## Example

Use the [research environment](AUCTION_V2.md) with the local OpenHex reference engine and an archived replay. The argument `stop` is the exclusive event offset. In this case the prefix ends at event 1047, immediately before Blue's first spending decision on roll 55.

```python
import json
from pathlib import Path

from bots.practice import Normal
from evaluations.goal_rshield import Candidate as Shield
from evaluations.goal_v2sites import Candidate as Sites
from evaluations.r_position import branch

doc = json.loads(Path(".local/ladder/live2/replays/7f327bb4b00c4b2d.json").read_text())
for policy in (Sites, Shield):
    row = branch(doc, 1048, policy, seed=90585000, rivals=Normal)
    print(policy.LABEL, row["hero"], row["winner"], row["actions"])
```

Both policies start from the same sampled hidden state. The simulator matches the dice, development draws and theft streams by seed and action type. Changing how many times an action occurs or who acts can still change which player receives the next draw. `actions` counts the continuation. The final turn number is absolute. The hero's market summary includes its observed history before the fork. The helper injects the filtered event prefix into each local seat at its first decision. Run parallel branches in separate processes because the scoped Seat replacement is process-wide.

## Information boundary

- Only the selected event prefix, initial board, turn order and rules are used to reconstruct play. The completion status is checked for eligibility. No winner, final score, suffix, game clock or replay identifier is a policy input.
- By default `sample_prefix` first applies the reference engine's event filter for the active seat. It keeps that seat's own development draws and the identity of thefts it participated in. It branches over possible unknown thefts in proportion to the victim’s cards. Between thefts, a recorded payment or price imposes a lower bound and a public Monopoly haul gives an exact count. Histories reaching identical hands merge by total probability with a weighted representative path. Known thefts contribute their likelihood. The support limit of 50,000 hand states per step raises an error if exceeded.
- Each publicly played rival development card is assigned to an unused purchase from a preceding turn by that player. The remaining unobserved purchases draw without replacement from the original card composition after removing the hero's known purchases and publicly played rival cards. Prior completed turns reaching the victory target invalidate a sample. A rejection limit raises an error and never silently substitutes the recorded identities.
- The simulator reconstructs all inventories so the rules engine can validate actions. Each agent receives only its own filtered history and view. Never pass `post_production` output or the other seats' histories to a policy. Calling `branch(..., recorded=True)` preserves the historical simulator identities at the decision. This optional diagnostic is hindsight-conditioned and unsuitable for comparing policies as if those hands were known in play.
- Sampled worlds form a neutral, feasibility-constrained prior. The sampler does not model how a private hand might motivate an earlier choice. Choosing a legal older purchase for each reveal does not create an exact posterior over development histories. Repeated simulations are conditional sensitivity checks.

## Supported scope

The input must be an unmodified raw OpenHex archive with the standard four-seat ten-point rules and random dice. Use a normal `diceRolled` followed immediately by `resourcesProduced`. Starting at a seven, during an offer or discard, or after a player has left is unsupported. This reconstructs the public position and known cards. It cannot reconstruct network delays, client deadlines, a live bot's private search state, or the precise asynchronous order in which outstanding prices appeared.

Run `python -m unittest tests.test_r_position tests.test_rshield`. The optional archived fixture checks that the selected filtered state and entire event prefix are invariant across sampled assignments, and that a changed future or hidden theft and purchase labels cannot change the sampled position. It reproduces the recorded Sites development purchase, then exercises the alternative city, Year of Plenty and road sequence through the actual local engine.

## Replay parity

The first six archived ranked games under `.local/ladder/live2/replays` supplied 75 eligible starts on our seat. The counts were 7, 12, 11, 11, 16 and 18 in order of game identifier. For each start, a sampled prefix with seed 7610000 plus the zero-based production event index gave the same full seat-filtered public state, own inventory and seat-filtered event history as the historical prefix. No sample exhausted the compatibility budget.

Sites reproduced the next recorded decision on all 75 starts. The comparison executed the proposed action in the official local rules and compared the resulting first event to the recorded first event. It ignored the randomly drawn card identity and normalized unordered edges and resource lists. The R33 Finisher made identical first choices at those starts. Shield changed one, at event offset 1048 of `7f327bb4b00c4b2d`. These checks cover the first decision after production only. They do not establish parity later in the turn or during an asynchronous trade.
