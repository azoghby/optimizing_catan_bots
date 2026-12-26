# Selective deals

`evaluations.goal_v3deal.Candidate` is an opt-in test of the interaction between [rival funding](V3_TRADE.md) and [selective retries](V3_MARKET.md). The shared Auction V2.2 chooser runs once. On ordinary proposal menus Market can replace a worse request after unanimous rejection, preserving exceptions for plausible suppliers with earlier willingness to pay. Trade checks the resulting accept, counter or confirmation for newly funded rival purchases. Proven winning proposals bypass menu repricing and Trade preserves proven winning confirmations. There is no new data access, observer, threshold, rollout, default or ranked setting.

## How often could the two rules interact?

The [completed panel1 comparisons](V3_INTERACTION.md) used 128 matched boards. Trade won 60 games, Market 53 and V2.2 49. **There is no combined win estimate.** These exploratory results came from screening seven candidates.

Market first diverged on 120 boards and Trade on 65. On all 59 boards where both changed an action, Market changed a proposal first. The table checks how often that earlier change altered observable economic actions before the original Trade decision.

| First control move changed by Trade | Earlier economic difference with Market | First difference at or after that boundary | No economic difference throughout |
|---|---:|---:|---:|
| Accept | 5 | 0 | 18 |
| Counter | 6 | 3 | 9 |
| Confirm | 5 | 1 | 12 |
| Total | 16 | 4 | 39 |

To reproduce, use `evaluations.v3_changes.read` on `.local/v3/panel1/v3trade` and `.local/v3/panel1/v3market`. Match by seed, seat and field, checking common manifests and identical control action hashes, board IDs and winners. For each shared first change, let `n` count the entries from `evaluations.goal_v3temper_audit.material(control_trace[:trade_step])`. Compare the first `n` entries of the normalized Market and control traces, then compare the complete sequences. This projection removes unanswered or unexecuted negotiations and records completed exchanges by partner and terms. It retains all other moves. Equal prefixes can still hide different messages, beliefs or random outcomes.

On 16 of 59 shared boards, even the earlier economic sequence changed. Counting both components' historical gains as additive would be unsound. Test the combined policy directly against Trade on fresh matched boards. Include Market and V2.2 on those boards to estimate the interaction as (Deal − Trade) − (Market − V2.2). Check wins, retry burden, turn-level closures, bank costs and latency.

## Checks

`python -m unittest tests.test_goal_v3deal tests.test_v3market tests.test_v3trade tests.test_v2win`

The focused fixtures exercise actual repricing, the supplier exception, city funding under a private hand swap with a fixed public posterior, and a winning road line under forced adverse pricing. These checks cover the composition and specific information boundaries. They do not certify every inherited observation path.
