# Auction V2 threat experiment

`evaluations.goal_v2threat.Candidate` inherits Auction. It is an isolated challenger. The offline bot, game engine and OpenHex entry point are unchanged. This experiment evaluates two questions.

- How much additional chance of a finish does a particular trade give its recipient?
- Would stealing from another player or blocking a different resource disrupt a credible finish?

## Recorded examples

### Game 24, b2758fa9e9094621, White before trade 185

White had eight actual points and six visible. Orange also showed six, with four settlements, Longest Road, four played Knights and two cards down. Red held Largest Army with four Knights. Orange had a legal fifth settlement at node 42. The White-filtered log yields two possible resource allocations, both giving Orange two wood, three brick, one sheep, five wheat and one ore. The uncertainty lies between Red and Blue.

After removing public plays and White's own cards, five Knights, three victory points, one Road Building and one Year of Plenty remain unseen. Under an exchangeable prior, 15 of the 45 possible pairs are Knight plus victory point. This is a **one-third chance of that combination**, conditional on the simplified prior. The observed win followed exactly this line. A Knight before the next roll took Army, and the settlement completed the win. The stolen wood and rolled ore were unnecessary.

White paid two wood for a brick. Orange could fund the same finish before and after the counteroffer. The model detects the danger while assigning the trade zero incremental finish risk. Refusing that trade alone would not have stopped the recorded finish. Earlier disruption or a faster finish by White would need separate counterfactual analysis.

The test reconstructs public buildings, roads, relevant port access, played cards and the seat's two resource worlds. It uses placeholder rival development types. It does not reproduce the complete map, earlier history or Knight history weights.

### Game 18, b8c01bdde14444ae, Red on turn 68

White could take Longest Road and draw a development card after Red's counteroffer 307 in one third of the weighted hand samples. Getting three points in three unseen cards has probability 10/220. The resulting incremental finish estimate is 1.52 percentage points. The alternative asking for two wood removes the line. The estimate is below the default intervention threshold. Identifying a low-probability loss in hindsight is insufficient evidence to forbid that deal.

## Decision model

The model enumerates hidden victory points jointly with playable Knights, Road Building and Year of Plenty. It conditions on a still-unfinished game, subtracts purchases this turn from playable cards and applies existing evidence for skipped Knight opportunities. It compares mutually exclusive development plays, without ever adding a Knight to the same turn as free roads. It considers up to two additional draws without replacement. A single accounting pass for each hidden hand avoids summing overlapping finishes.

The model reuses public road search up to three edges, building supply, port prices and bank stock. It includes Army plus paid Road, Road plus a city or existing settlement site, ordinary two-build plans and hidden points. Active players' repeated requests at distinct prices modestly lower the trade intervention threshold. The policy compares only compatible resource hands and averages positive increases in finish mass. It preserves a modeled immediate win for the active bot and tries safer confirmations before cancelling.

The baseline trade thresholds are 8 percentage points for a response and 16 for confirmation. Holding Longest Road halves them. Distinct prices for a repeatedly requested input multiply the response threshold by 0.75. For the robber, the challenger values removal of each possible stolen card by multiplicity, then tests whether one blocked tile would restore a finish. It discounts later seats and changes Auction's decision only above 12 percentage points of extra disruption, avoiding new self-blocks. These thresholds are hypotheses, not learned parameters.

## Validation and limits

Run `python -m unittest tests.test_v2threat tests.test_goal_swing tests.test_goal_finalpoint` with the repository's ladder engine and evaluation environment. Eight focused tests cover the two replays, hidden-card substitution, Knight availability and Army ties, one-development-play limits, repeated requests, an immediate losing offer, protection of an own winning confirmation and a theft that breaks the settlement recipe.

In a 100-call local check the incremental trade-risk helper took about 0.14 ms median for game 24 and 0.32 ms for game 18. These are warmed fixture timings, excluding event observation, Auction search and other decision overhead. Full matches and fresh boards are needed before promoting the challenger.

The model estimates current funding under a simplified prior. It does not simulate all subsequent rolls, other trades, replacement draws after theft, opponent Monopoly or the Knight's prospective stolen resource. It does not jointly constrain all rivals' development hands by their visible scores. For confirmations it estimates what the partner could fund with the exchanged cards before intervening rolls. Its tile estimate isolates one production event, omitting other payouts on the same roll. The three-edge road bound misses longer joins. The model compares plans at fixed resources and does not generate proactive defense moves outside trade and robber decisions.
