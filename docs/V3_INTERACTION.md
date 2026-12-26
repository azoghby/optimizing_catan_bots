# Which trade changes deserve another test?

**Validate V3trade first.** The rule that prices a rival's potential purchase won 60 of 128 games versus 49 for frozen V2.2. It earned fewer net cards, yet the active rival often lost a chance to build on the turn of a declined trade. Test selective retry suppression as a secondary addition. Broad population repricing looks less promising.

## Shared control

The three comparisons used the same 128 boards, with eight repetitions per seat and lineup. A material difference means the action sequences differ after removing unexecuted negotiations and normalizing confirmations to partner and exchanged goods. This description follows the [adaptive audit](V3_TEMPER.md). It does not reconstruct private outcomes.

| Policy | Wins | First changes | Material changes | Gains / losses | Win difference in points [95% interval] | Exact p |
|---|---:|---:|---:|---:|---:|---:|
| V3market, selective retries | 53 | 120 | 33 | 6 / 2 | +3.13 [−0.78, +7.03] | .289 |
| V3adaptpop, fixed population pricing | 51 | 128 | 90 | 15 / 13 | +1.56 [−6.25, +9.38] | .851 |
| V3trade, rival purchases | 60 | 65 | 52 | 15 / 4 | +8.59 [+2.34, +14.84] | .019 |

These are screening comparisons. V3trade's unadjusted p becomes .134 under a conservative Bonferroni correction for the seven challengers in this panel. All arms share V2.2's outcomes. Replicate on fresh paired boards before promoting a policy.

| Lineup, 32 boards each | V2.2 | Market | Population | Trade | Trade gains / losses |
|---|---:|---:|---:|---:|---:|
| Normal | 11 | 12 | 10 | 13 | 2 / 0 |
| Mixed | 11 | 13 | 8 | 15 | 6 / 2 |
| Resistant | 15 | 15 | 16 | 19 | 4 / 0 |
| Novel | 12 | 13 | 17 | 13 | 3 / 2 |

V3trade's direction was positive across fields, with the smallest margin in Novel. Population pricing swung from three fewer Mixed wins to five more Novel wins. The [separate learning panel](V3_TEMPER.md) compares personal updates against population pricing on different boards. Its Novel result cannot establish a universal policy ordering.

## Resource margins and failed asks

Domestic net cards count resources received minus paid across all exchanges involving the hero. Active net covers the hero's own turns and passive net the remaining turns. A bank fee is exports minus imports. Card counts omit resource scarcity, build timing and the value of denying rival growth.

| Policy | Original offers | Hero deals | Active net | Passive net | Bank fees | Worse retries | Retry fills via counters |
|---|---:|---:|---:|---:|---:|---:|---:|
| V2.2 | 16,361 | 2,000 | +186 | +392 | 1,294 | 1,507 | 11 |
| Market | 15,577 | 1,987 | +189 | +390 | 1,326 | 332 | 2 |
| Population | 16,158 | 1,980 | +150 | +365 | 1,332 | 1,650 | 17 |
| Trade | 16,158 | 1,904 | +178 | +349 | 1,272 | 1,470 | 11 |

A worse retry asks each supplier to give at least the same quantities and receive no more than an earlier offer, with one strict difference, after all three rejected and before any new stock or willingness signal. **None of these retries directly executed in any arm.** A counter could still lead to a deal. Market reduced these asks by 78%. The 120 first changes produced 16 immediate deals versus one for control, but from those decisions through turn end the totals were 36 versus 39. Population pricing likewise raised the first-offer closure count from 33 to 52 while remaining turn closures moved from 103 to 99. A faster first deal need not increase total trade volume.

Paired changes per own turn use each board's entire game and give every board equal weight. Brackets show 95% percentile intervals from 5,000 paired resamples within seat and lineup. Total net includes off-turn exchanges. The position of a terminal turn and duration can change.

| Policy | Offers | Own-turn deals | Total domestic net cards | Bank fees |
|---|---:|---:|---:|---:|
| Market | −.377 [−.478, −.285] | +.003 [−.012, +.017] | +.001 [−.016, +.020] | +.015 [−.009, +.037] |
| Population | −.166 [−.326, −.010] | +.001 [−.028, +.029] | −.029 [−.063, +.006] | +.021 [−.025, +.070] |
| Trade | −.034 [−.111, +.045] | −.013 [−.025, −.002] | −.021 [−.034, −.009] | −.004 [−.026, +.015] |

## Who benefits when we decline?

Compare the common prompt at V3trade's first change. A supplier substitution means another rival executed the exact original order or one of its linked counters. A purchase counts a road, settlement, city or development card later in the same active turn. Growth counts only settlements and cities. Each row shows V2.2 → V3trade, and all outcomes include subsequent decisions by both sides.

| First change | Boards | Hero fills this order | Other supplier fills | Active seat purchases | Active seat grows | Hero gains / losses |
|---|---:|---:|---:|---:|---:|---:|
| Accept → decline | 27 | 20 → 0 | 5 → 8 | 18 → 12 | 8 → 4 | 8 / 2 |
| Counter → decline | 18 | 7 → 0 | 2 → 2 | 9 → 6 | 2 → 1 | 2 / 1 |
| Confirm → cancel on own turn | 20 | 20 → 0 | n/a | 13 → 10 | 5 → 6 | 5 / 1 |

Across all 45 first incoming changes, an outside supplier filled seven orders in both arms and three additional orders only after the veto. Of the 20 baseline acceptances that actually closed, two were replaced at the original terms and one via counter. Across the 45 turns, the active rival bought something in both arms 18 times, in control alone nine times and in V3trade alone zero times. Five turns lost a settlement or city and none gained one. The active rival eventually won 15 versus 11 of these games. The alternative supplier won one of its ten V3trade games with such a fill. The bidder can trade again on different terms, and a later purchase need not consume the received cards.

Over all 128 games, rival-to-rival deals following an explicit hero refusal rose by .00368 per table turn [.00076, .00682]. All rival-to-rival deals rose by .00223 per table turn [−.00116, .00588]. Some extra deals shifted to rivals. The evidence for more trading among rivals overall is weak. The conditional first-change groups and later winners are descriptive. They cannot isolate the causal effect of one refusal.

## Combination decision

Market and Trade each changed the material action sequence on 15 common boards, with another 18 Market-only and 37 Trade-only. Their winner flips overlapped twice. Since the control is shared, a simultaneous flip necessarily has the same sign. The apparent separation does not imply additive gains. **Market changed the first action earlier on all 59 boards where both altered a decision.** Even a rejected proposal can change the subsequent negotiation history before a risk check.

1. Confirm Trade against frozen V2.2 with fresh matched boards, including the [independent lineup](V3_RIVALS.md). Record rival purchase timing and hero resource losses alongside wins.
2. If compute permits, run a four-arm matched test with control, Trade, Market and their combination. Predeclare the combination versus Trade as the incremental comparison. Report the boardwise interaction in wins, combined minus Trade minus Market plus control. Retain the entire grid and track proposal reductions separately from strength.
3. Defer broad repricing. It changed 90 material sequences, lowered resource margin, and exposed strong variation across lineups. No lineup-specific dispatch is justified.

## Reproduce

Run in the pinned environment with completed panel1 comparison folders for these three policies, revision `6f09e2fcf06c62637a886b0dac6714b582ad9d6f`, seeds 131003000–131003127. The reader reproduces each completed report, trace hash and change map, checks shared controls and reconciles market ledgers. No game execution or networking is needed.

```sh
python -m evaluations.v3_market_interaction .local/v3/panel1
python -m unittest tests.test_v3_market_interaction tests.test_v3_changes tests.test_v3temper
```

Summary tuples give pairs, changed actions, changed material sequences, gains and losses. Matrix rows give offers, own-turn deals, domestic net and bank fees per own turn, then rival deals and third-party fills after hero rejection per table turn. Columns give paired difference and interval endpoints.
