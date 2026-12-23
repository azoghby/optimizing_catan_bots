# Auction V2 route planning

**Status** Experimental proposal ordering. The policy is isolated in `evaluations.goal_v2plan.Candidate`. It leaves the offline game and ranked adapter defaults unchanged.

## Strategic opportunity

Auction's bid generator gives a funded city, settlement, development and road fixed values of 1.48, 1.42, .89 and .46. It can favor buying a card even when a single road would win. In the regression position our road has length four and we have eight points. Trading sheep for brick buys a fifth road, while trading wood for ore buys a draw. The challenger prefers the road despite its lower bid score. Once we hold the award, the same prices favor the draw.

The change applies only to already profitable own-turn proposals in four-player games to ten, with four to nine actual points. It preserves Auction's proposal cap, repeated-price check, supply test, acceptance policy, search and opening. It cannot rescue a winning bid discarded before ranking.

## Comparing routes

1. Count our remaining points including our own hidden VPs. Enumerate up to two compatible new settlements, legal city upgrades, a possible extra access road, paid Longest Road captures within three placements and up to five development purchases. Count returned settlement pieces. Recompute from the current board on each bid. The bounded road search checks real connections and cuts. For conservatism, an award line may include existing settlement sites but gets no automatic credit for new sites on its path.
2. Subtract public development plays and our own hand from the original composition. Compute joint Knight and VP draw probabilities without replacement. Separate hands finishing on VPs alone from those needing Army. Include held Knights and the minimum number of future turns to play enough Knights to beat the current holder. A newly purchased Knight cannot score immediately. The remaining deck length caps draws. Neither its order nor rival private cards enter the calculation.
3. Compare the quoted post-trade hands against every bundle now and after one, three and six rounds. For immediate payment, use integer port lots, reserve recipe inputs and check bank stock. Later estimates use mean production at the existing sites and discounted exchange credit for surplus. A rival showing at least eight points shifts weight toward earlier horizons. Keep the best available route per horizon and add its weighted score to Auction's original price score.

This is an affordability heuristic. It does not simulate sequential investments, future blockers or award retakes. It undervalues alternate routes longer than the bounded search and cannot forecast unknown development selection biases. Its late-horizon scores are not calibrated win probabilities. A separate opponent-acceptance ranker would need explicit integration because both use Auction's same rank hook.

## Validation

Run `python -m unittest tests.test_v2plan tests.test_goal_opposition tests.test_goal_priced` in the [development environment](OPENHEX.md#run-a-local-check). All 17 tests passed, including six new tests covering road geometry, joint draw probabilities, Knight timing, bank stock, private-information isolation and game-mode scope.

Four matched-stream local OpenHex smoke games on seeds 432178–432181, seats 0–3 respectively, against the local default Normal field completed without invalid actions. The challenger won one. Instrumenting the rank function showed 124 different choices from the original maximum among 582 calls on the same visited positions. Total wall time inside ranking was 2.73 seconds across the four games, with a maximum of 97 ms under concurrent load. These were legality and behavior checks. Strength requires paired full-game trials against unchanged Auction.
