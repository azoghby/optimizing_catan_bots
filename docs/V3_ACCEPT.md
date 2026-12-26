# Incoming acceptance ablation

`evaluations.goal_v3accept.Candidate` is a local challenger derived directly from frozen Auction V2.2. Only when V2.2 would accept an incoming offer in a four-player ten-point game does the bot apply the unchanged [Trade margin](V3_TRADE.md). A positive margin selects a legal rejection. Missing evidence, nonpositive margins and a missing rejection leave the original move intact. Counteroffers, proposals, cancellations and confirmations never enter the check. The V2.2 observation hooks and ranking method are inherited unchanged. The incremental cache supports this class.

## Reach at previously observed first disagreements

[Full Trade](V3_TRADE_REPLICATION.md) first diverged on 65 of 128 screen boards and 121 of 256 replication boards. Of those initial prompts, **27/65 and 53/121** were incoming acceptances eligible for this narrower rule. That is 21.1% and 20.7% of the complete panels. The remaining changed prompts were counteroffers (18 and 23) or confirmations (20 and 45). They pass through here. The 63 and 135 unchanged boards remain in the denominator.

| Panel | We pay | We receive | Incoming vetoes | V2.2 filled with us | Full Trade filled with another seller |
|---|---:|---:|---:|---:|---:|
| Screen | 1 | 1 | 3 | 3 | 0 |
| Screen | 1 | 2 | 23 | 16 | 8 |
| Screen | 2 | 3 | 1 | 1 | 0 |
| Replication | 1 | 1 | 10 | 5 | 2 |
| Replication | 1 | 2 | 37 | 20 | 17 |
| Replication | 2 | 2 | 3 | 3 | 0 |
| Replication | 2 | 3 | 3 | 2 | 1 |

The offered card count favored us on 24/27 and 40/53 prompts. Equal counts do not imply equal resource value. Fills track the same original order including linked counters. They can involve different prices. A partner may also select another supplier despite our acceptance. The columns describe separate historical arms and can overlap.

These counts classify the first differing choice from completed traces, without running the policy. They cannot measure future interventions when a skipped veto changes the path. Full Trade’s outcomes in these subsets include all later interventions. There is no win estimate for the acceptance-only policy yet. Use fresh matched boards against V2.2 before considering promotion. No price, resource or score threshold was adjusted from either panel.

## Reproduce

Run the tests and the following reader in the pinned local environment. It verifies both completed ledgers. The counts use the hero's perspective.

```sh
python -m unittest tests.test_v3_accept tests.test_v3trade tests.test_v3_trade_replication
python - <<'PY'
from collections import Counter
from evaluations.v3_trade_replication import analyze

for folder in ('.local/v3/panel1/v3trade', '.local/v3/trade256'):
    cases = analyze(folder, cases=True)['cases']
    first = [r for r in cases if r['kind'] == 'accept']
    assert all((r['turn'] - 1) % 4 != r['seat'] for r in first)
    price = lambda r: (sum(r['give'].values()), sum(r['take'].values()))
    print(folder, len(first), len(cases))
    for key, n in sorted(Counter(map(price, first)).items()):
        group = [r for r in first if price(r) == key]
        print(key, n, sum(r['before']['fill'] for r in group),
              sum(r['after']['other'] for r in group))
PY
```
