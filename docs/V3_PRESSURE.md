# Anonymous economic stress field

Use `evaluations.v3_pressure.field_for(seed, seat)` in a separate local calibration. It returns four classes with `None` at the hero seat. For a fixed seat, six consecutive blocks of four seeds cycle through all six rival orders. No arena registration, production policy, offline mode or ranked profile changes here.

[The transfer audit](V3_SHIFT.md) found that strong archived players bought .315 development cards, played .158 knights and averaged −.036 active domestic card balance per own turn. Matched local rivals averaged .238, .117 and −.140. This field stresses those three dimensions together. Its rules are hypotheses and have no fitted names or board IDs.

## Three rivals

- **Pressure** uses Normal board play and Busy negotiation, with at most two distinct original bids per turn, a .22 utility floor on incoming trades and no substitutions. It discounts costly bids, preferring parity. It permits spending extra cards for a newly funded city or available settlement. It leaves responses and confirmations to the base evaluator when already at eight actual points.
- **Mobilizer** broadens the market to four bids, a .135 floor and substitutions. It permits paying the full bank price to complete an immediate development purchase. Pressure requires a port price of three or less. Both let an initial domestic bid go out before diverting a later bid to a bank conversion.
- **Dealer** retains V2.2's public inference, city funding, tactical finish checks and negotiation, capped at four bids. Its timed rollouts are disabled to avoid clock-dependent behavior and control costs.

Starting at OpenHex table turn 25, the first two rivals can buy a legal development card before ending, bargaining or banking if neither a city nor a settlement is immediately legal. Mobilizer can also divert an early paid road when its route is shorter than three and the hand cannot pay for both road and settlement. They never replace a selected card play, mandatory action, free road or a board decision at seven or more actual points. If the base planner would roll with an old legal Knight and trails or ties the highest public opposing Knight count, Mobilizer plays it. Pressure additionally requires one prior Knight of its own or two by a rival.

All new choices use the acting player's hand, legal menu, public turn, trade history, bank availability and public board or Knight counts. The base policies run through the existing filtered seat adapter. No identity, fixture index or result enters strategy. The seed controls seating only.

## Checks before calibration

Run `python -m unittest discover -s tests -p test_v3_pressure.py` in the OpenHex research environment. Seven synthetic tests cover rotations, legal pre-roll timing, paid projects, price direction, bank inputs, late safeguards and action stability under a swap of unseen rival cards and reversal of deck order.

A separate one-step check used the archived filtered seat prompts for v2stress seeds 96230000–96230011, starting at table turn 25. For each game and turn take the first active post-roll prompt with no pending action or trades, all three development resources in hand and a nonempty deck. Each new Busy variant drew in 31/48 such prompts versus 24/48 for Busy. On the first pre-roll prompt per turn with an available Knight and no card played, each played 14/17 versus 12/17. No alternative action was executed. Different price rules can also affect these counts.

For the first six seeds, the first ten ordinary active, ten active bargaining and ten incoming bargaining prompts per game from turn 25 gave 180 prompts per role. All 540 calls returned moves through the filtered adapter. Observed median and p95 adapter times were 7.2 and 17.7 ms on this machine. These prompts are selected for coverage and do not estimate full-game rates, acceptance or strength.

## Calibration decision

Compare actual executions, active net cards, paid settlements and cities, dev purchases, Knight use and bank fees by own turns 1–6, 7–12 and 13–18. Keep the four historical lineups fixed. If bargaining volume falls disproportionately or development pressure crowds out production, treat this as a stress scenario only. A closer economic profile alone does not establish a stronger opponent or improved transfer to ranked play.
