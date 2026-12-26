# What changed when Auction adapted its bids?

**Keep the population and adaptive policies frozen.** On the 128 completed learning boards, within-game reply updates changed the first bid sequence everywhere but left the executed actions identical on 69 boards. The negative Novel result warrants replication. The evidence does not support disabling adaptation when opponents bid frequently.

## Whole-board results

The comparison isolates the within-game reply update. Both policies already weight prices by estimated supplier support. Population won 54/128 and Adaptive 56/128, with 12 gains, 10 losses, a paired change of +1.56 percentage points (95% interval −4.69 to +7.81) and two-sided exact p = .832. The completed report recorded no timing fallbacks, partial searches or over-budget moves.

| Field, 32 boards each | Population wins | Adaptive wins | Gains / losses | Same material actions | First material difference on changed bid's turn |
|---|---:|---:|---:|---:|---:|
| Normal | 13 | 16 | 4 / 1 | 17 | 2 |
| Mixed | 12 | 14 | 3 / 1 | 19 | 0 |
| Resistant | 11 | 13 | 2 / 0 | 20 | 2 |
| Novel | 18 | 13 | 3 / 8 | 13 | 2 |

Novel supplied half of the 22 winner flips. Its 3/8 split gives two-sided exact paired p = .227. Comparing flip directions against 9/2 elsewhere gives two-sided Fisher p = .030, an exploratory contrast selected after looking at four fields. Other subgroup checks and repeated opponent styles further limit interpretation.

Material actions omit proposals, rejections, acceptances and cancellations. Confirmations retain the partner and exact cards exchanged, normalized to the active player's perspective. This tests equality of visible action streams, without reconstructing rolls or private draws. In Novel, the first material difference was two different trades on nine boards, a trade versus another action on nine and a development purchase versus a road on one. On four boards that first difference involved only rivals, including two gains and two losses. Unexecuted offers can still affect later beliefs and decisions.

## First differences and execution

Every first difference was a hero original bid. Both arms requested two cards for one on 95 boards, kept the same price ratio on 105, and offered the same cards on 96. In 101 pairs the set of exact original terms tried from that point through turn end was identical. Order, responses, multiplicities and confirmation can still differ. The two arms tried each other's first changed offer on 104 boards.

Entries below give population → adaptive counts. Acceptance means at least one supplier accepted the original. Closure also includes execution of a linked counter, matched by trade ID. A responder contributes only its first explicit reply to each original. Silence contributes no presumed rejection.

| Field | First bid accepted | First bid closed | Deals through turn end from divergence | All original bids | Bids drawing acceptance | Original closes | Counter closes |
|---|---:|---:|---:|---:|---:|---:|---:|
| Normal | 2 → 2 | 2 → 4 | 15 → 17 | 3,982 → 4,155 | 298 → 310 | 256 → 257 | 117 → 124 |
| Mixed | 2 → 4 | 2 → 4 | 9 → 9 | 4,283 → 4,213 | 270 → 259 | 211 → 214 | 116 → 110 |
| Resistant | 2 → 4 | 2 → 4 | 10 → 10 | 3,802 → 3,822 | 277 → 296 | 205 → 215 | 43 → 47 |
| Novel | 3 → 6 | 3 → 6 | 10 → 10 | 3,786 → 3,652 | 381 → 378 | 290 → 294 | 76 → 61 |

Novel's overall deal yield was 366/3,786 versus 355/3,652, about 9.7% in both arms. One-for-two deals went from 150/2,842 to 138/2,730 while one-for-one deals went from 155/744 to 152/709. Exposure and game length can change after the first bid. There is little support for attributing the loss gap to a collapse in acceptance. First-deal timing and resource allocation deserve separate tests.

## Anonymous evidence

Count rival original bids strictly before the first difference and divide by the current table turn number, including the partial current turn. The mean across boards was 0.47 Normal, 0.49 Mixed, 1.22 Resistant and 2.25 Novel. At least two rival bids per elapsed turn occurred on 22 boards (20 Novel). This group had four gains and seven losses versus eight gains and three losses elsewhere. The first-difference stopping time depends on both policies. These descriptive groups largely identify the lineup and offer little independent evidence for routing by behavior.

For each observed hero offer, forecast each rival's first explicit reply from strictly earlier answers on that board. On Adaptive's own Novel trajectory, three-class Brier fell from .158512 with the population prior to .152407 with personal updates. Weighting successive third-party replies by 1, 1/2, 1/3 and so on within a turn, seat and price gave .152466. Using only replies to our bids gave .153303. The same ordering held on the population trajectory. Repeated third-party evidence alone is a weak explanation for the losses.

## Experimental counter credit

Adaptive ranks with an acceptance estimate plus a quarter of counter probability. Evaluate this component alone as a proxy for eventual execution with the specific respondent. Use first explicit replies to hero originals, compare against exact confirmations, and include no supplier support multiplier. This score was designed for ranking, so lower squared error can simply reflect shrinking predictions for a rare event. It does not validate changed choices.

| Field on Adaptive trajectory | Existing .25 | Learned discount | Fixed .10 | Acceptance only |
|---|---:|---:|---:|---:|
| Normal | .031209 | .030654 | .030210 | .030054 |
| Mixed | .025693 | .025367 | .025027 | .024976 |
| Resistant | .021761 | .021687 | .021523 | .021498 |
| Novel | .030526 | .030467 | .030449 | .030533 |

`evaluations.goal_v3temper.Candidate` keeps response learning and lowers counter credit to .10. `Learned` keeps .25 for the population prior. For each supplier and original price, estimate counter execution using two successes in eight pseudo-observations, plus earlier resolved first counters to our bids on completed turns. Multiply the observed counter count by the estimated execution rate divided by .25, capped at one. Transfer the remaining mass to rejection for scoring only. This leaves direct acceptance probabilities unchanged. Rival names, roster, field and seed never enter either policy. Both preserve the late-game bypass and feasible-supplier check.

On 200 older cached premium prompts, fixed .10 changed four choices and Learned changed one relative to Adaptive. Each changed one price ratio. This is a conditional opportunity check on existing prompts. No new games were played. The learned rule adds work and falls short of the simple .10 version on every field and trajectory. Neither is a priority for a full screen given the limited exposure and small proxy changes.

## Reproduction

The completed comparison uses revision `62e083fedbd60f3cb36803e6f8678a49d7c085af`, seeds 131004000–131004127. The local audit reproduces the completed report, validates trace hashes and ledgers and checks exact own-turn execution totals. Use the pinned Catanatron and OpenHex environment.

```sh
python -m evaluations.goal_v3temper_audit .local/v3/learning128
python -m evaluations.goal_v3temper_audit --prompts
python -m unittest tests.test_v3temper
```

For each field, arm totals are originals, offers drawing acceptance, offers drawing counters, direct executions and linked counter executions. Population prints first. Subgroup tuples give boards, gains and losses for absent then present. The forecast losses pool responses within each trajectory. Branches are correlated, and these figures have no independent confirmation.
