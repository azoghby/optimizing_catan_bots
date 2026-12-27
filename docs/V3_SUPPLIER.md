# Opponent production and supplier pricing

**Test separately before promotion.** V3supplier vetoed 18 of 147 observed V2.2 acceptances. [V3accept](V3_ACCEPT.md) vetoed 19. Only two decisions overlapped. The production test often intervened before the buyer reached six visible points. The [funding audit](V3_FUNDING.md) suggested that sales to active players can finance early production and that preserving our own economic gains matters.

## Matched recorded prompts

The sample comprises the first 32 completed trade256 control boards (131006000–131006031), eight per original lineup. All recorded V2.2 supplier acceptances up to the last nonterminal turn were replayed with the same seat-filtered histories. V2.2 reproduced all 147 decisions. Every changed reply was a rejection of the same order and passed OpenHex reference validation. No changed reply was executed.

| Observed on the original V2.2 path | V3supplier | V3accept |
|---|---:|---:|
| Vetoed acceptances | 18 | 19 |
| Boards with at least one veto | 14 | 14 |
| Buyer below six visible points | 15 | 0 |
| We would receive more cards than we pay | 9 | 15 |
| Buyer actually confirmed our acceptance | 12 | 6 |
| Of those, buyer built a city or settlement that turn | 8 | 2 |

These are repeated decisions on the same boards. A buyer may substitute another seller, trade at a port, or already have the necessary ingredients. A veto could hurt our own growth. The last two rows describe subsequent recorded actions and were never decision inputs. Terminal turns are excluded, so these counts cannot characterize immediate game-ending transfers. A future matched screen should compare actual win differences, lost production and replacement suppliers on new boards before considering any deployment.

## Decision rule

The opt-in class `evaluations.goal_v3supplier.Candidate` inherits Auction V2.2 and intervenes only after an incoming acceptance in a four-seat ten-point game. Missing or stale posterior evidence, no compatible hand samples, missing legal rejection or a nonpositive margin retains the original reply. Existing confirmations, proposals, counters, proven wins on our turn and earlier risk rejections are unchanged.

Structural production sums printed probability pips at public buildings, counting cities twice. A temporary robber does not change this measure. Each seat's best funded production opportunity uses the most productive legal city upgrade, settlement or settlement after one road. The calculation respects pieces, connected edges, bank stock and ports. It credits only one competing project per hand.

For the buyer, condition the existing public hand samples on ability to pay the offered bundle. Average positive increases in the best immediately funded production. Scale that increase by the buyer's production divided by the leading opponent's production, and by twice the buyer's production divided by our combined production. These factors make deals with a strong buyer more expensive when we are behind, without a categorical point cutoff.

For our own return, take the maximum of immediate production improvement, half the pips of a project newly brought within one card, and three pips for newly funding a development card. Keep an additional two-pip cushion plus two per extra card received. Reject only when scaled rival acceleration exceeds that allowance. These fixed weights are experimental judgments. They are not fitted conversion rates. The proxy ignores future contests for the site, future trade negotiations, multi-project turns and the buyer's ultimate intention.

## Reproduction

Run `PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 nice -n 15 python -m evaluations.goal_v3supplier` in the local OpenHex research environment. Run `python -m unittest discover -s tests -p test_v3supplier.py` for the synthetic checks. No network, new matches or ranked profiles are required.
