# Can a supplier spare the extra card?

**A small first-offer challenger is worth testing.** One-for-two offers closed more often when at least one supplier could pay the entire request and retain a copy of a requested type. This pattern appeared in the ranked and elite archives and, more weakly, in the V2.2 control arms. The absolute probability stayed low. A parity offer may be much easier to close.

## Historical evidence

Each entry is direct executions over original one-for-two asks from the proposer's perspective. "Covered" means a single supplier demonstrably held the whole bundle, with no proven spare among any qualified suppliers. "Spare" adds evidence of at least one card remaining in one requested type. Unknown inventory is a separate group. First means the first original by that seat on that turn. A later counter does not count as a direct execution.

| Sample | All covered | All spare | First covered | First spare | Of first spare fills, proven seller |
|---|---:|---:|---:|---:|---:|
| V2.2, 20 ranked replays | 17/681 | 41/1,075 | 0/61 | 8/107 | 7/8 |
| All seats, 40 elite replays | 12/1,436 | 48/2,801 | 0/42 | 3/106 | 2/3 |
| Panel1 control, 128 boards | 101/2,455 | 39/847 | 5/204 | 5/72 | 3/5 |
| Trade256 control, 256 boards | 248/5,052 | 88/1,598 | 19/401 | 8/116 | 4/8 |

The ranked and elite groups use distinct completed four-seat games without departures. Two elite files with departures were excluded. The local groups count only V2.2 hero originals. The public tracker takes the minimum stock implied by proposals and acceptances, tracks exchanges, buys, discards and Year of Plenty, clears the monopolized resource for other players and lowers each possible victim stock by one on theft. It never uses a stolen identity, private development draw or later answer. Ranked logs also contain initial grants and production amounts. Local action logs omit both, so absence of proof there is especially common. First premium offers without full proof closed 1/49, 0/42, 53/1,106 and 82/2,209 respectively. These are descriptive, correlated observations with different boards, terms and supplier competition.

**Negative comparison.** First one-for-one asks with a proven spare closed 8/40 ranked, 96/489 elite, 9/34 panel1 and 19/75 Trade256. Asking for more on every order would put those easier transactions at risk. These prices are selected by different decisions, so the gap cannot estimate the effect of upgrading a given ask. On half of Trade256's first premium successes with proof, someone other than the proven supplier filled the order.

## Policy

`evaluations.goal_v3surplus.Candidate` inherits V2.2. It operates only while ranking the first ordinary original on a turn. V2.2 still decides whether to propose. The intervention keeps the same one-card payment and one requested card. It may add a second requested card or replace the companion in an existing premium. It skips premiums that already have a proven spare.

- One rival must be able to supply both cards and keep a copy of the newly requested resource. Two suppliers holding half each do not qualify.
- The new card must directly complete the materials for a feasible road, settlement, city or development purchase. The original terms must be missing that material. All purchase types affordable after the original, including via ports, must stay affordable. The saved input can therefore avoid a bank exchange.
- Stay inside the V2.2 menu and offer limit. Keep the city-funding safeguard. Fall back on incomplete evidence, a previous proposal this turn, six actual hero points, or any rival showing six points or showing points plus held developments totaling eight. The existing proof router, acceptance and confirmation checks remain intact.

Unlike response learning or retry suppression, this rule never estimates an opponent's preferences or reacts to a rejection. It replaces one proposed price, never schedules a new attempt and leaves later ranking to V2.2. Different responses could still change total negotiations. Offers are public, so another seat can reply. The score screen is conservative and cannot exclude every multi-point finish. This is an experiment only.

## Archived decisions

The bounded audit took the first six scheduled control boards from each archive, through table turn 40, including every first original in that range. It replays the historical prefix and gives both policies only the filtered view and events. The original decision reproduced on all 113 prompts. Five changed. No continuation ran and none of the revised prices has an observed success label here.

| Board | Turn | We pay | V2.2 requests | Surplus requests |
|---|---:|---|---|---|
| 131003001 | 2 | Wood | Brick, ore | Sheep, ore |
| 131003002 | 15 | Brick | Wheat | Sheep, wheat |
| 131003005 | 22 | Wood | Two brick | Brick, ore |
| 131006002 | 27 | Wood | Brick | Brick, wheat |
| 131006003 | 32 | Wood | Sheep | Sheep, ore |

Panel1 changed 3/57 prompts and Trade256 changed 2/56. Twelve boards give a reach check, not reliable frequency or strength estimates. Test on untouched matched boards, tracking the first price, eventual turn closure, purchases, offer count, bank spend and wins. Drop the intervention if fewer deals offset project access.

Run in the pinned local environment. Omit `--prefixes` for the historical count tables alone.

```sh
PYTHONHASHSEED=0 python -m evaluations.goal_v3surplus_audit --prefixes
python -m unittest tests.test_v3surplus tests.test_v3price tests.test_v2win
```
