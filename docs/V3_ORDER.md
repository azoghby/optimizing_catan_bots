# Does the simulator reproduce the order of trade replies?

**The simulator gives all three respondents a turn, always in the same seat order.** The [local loop](../evaluations/hexbridge/local.py) takes the first eligible seat in table order with the active player last. It restarts that scan after every action. In contrast, the [ranked client](../evaluations/hexbridge/ladder.py) polls independently. On its own turn with an open offer it waits for three acceptance or rejection records, for up to four seconds while more than twelve seconds remain. It rechecks that a state read before fetching events is still current. A counter is an answer to the local scheduler, but the waiting test only counts acceptances and rejections. Other clients may behave differently.

## Exposure in completed records

Count each original proposal once. An opponent's first acceptance, rejection or counter referencing that ID is its response. Count later responses on that original separately. Ignore a proposer's response to a counter. Link a confirmed counter back to its original, even if the original was cancelled first. For a live replay, compare with the order the local scheduler would have used on that game's turn order. Only completed standard four-player games without departures qualify. The four samples use different opponents. They measure exposure to scheduling variation, not a causal change in playing strength.

| Sample | Games | Originals | Fewer than 3 respondents | All 3 in a different order / all complete | Executed with incomplete replies / all executed |
|---|---:|---:|---:|---:|---:|
| Panel1 V2.2 control |128|26,361|0|0 / 26,361|0 / 3,673|
| V2.2 ranked archive |20|5,970|1,378|4,238 / 4,592|34 / 393|
| Earlier ranked archive |32|9,580|548|7,682 / 9,032|15 / 878|
| Competition archive |100|13,859|2,510|9,320 / 11,349|130 / 1,619|

The V2.2 archive had 4,413 first responders different from the local default among 5,965 offers with replies. It also had 1,077 additional responses by seats already counted on that original. The competition archive had 8,416 different first responders among 13,781 offers with replies, and 3,442 additional responses. Neither event order nor incomplete coverage alone identifies whether a bot was slow, silent, withdrew or was preempted by execution.

In panel1 the first seat in turn order answered first 19,584 times and the second seat 6,777 times. Seats three and four never answered first. The first, second and third respondents respectively accounted for 1,362, 1,263 and 1,048 of 3,673 completed exchanges. Of the 26,361 originals, 8,470 received an acceptance or counter and 1,857 received more than one such reply. The mix of policies and board positions differs by seat. These figures cannot tell us that moving first causes more trades.

## Opt-in check

[The adapter](../evaluations/v3_order.py) runs the existing local loop in a private Python function namespace with just its scheduler predicate replaced. It does not patch the engine, policy or bridge modules. It keeps the original active player, setup and mandatory actions, including discards. It can only change priority among off-turn seats that the original eligibility function already permits to respond. It does not withhold responses or simulate network delays, early closure, action withdrawal or repeated answers.

```python
from evaluations.v3_order import run

# For future isolated experiments only. Use the same keys in every paired arm.
row = run(seed, "expert", seat, hero_policy=policy, rival_policy=rivals,
          order="shuffle", salt=0, matched=True, action_limit=6000)
```

Use `native` as a parity control and `reverse` for the opposite fixed priority. The default `shuffle` hashes the game seed, schedule salt, public turn number, active color and respondent color. One priority ordering holds for that whole turn so later counters cannot consume random numbers or shift a later turn's schedule. The predicate never reads hand sizes, card identities, future events, policy identity or clock times. It does not share an RNG with the gameplay streams. The caller should preserve `reply_order` and `reply_salt` in dedicated manifests and avoid pooling repeated schedules as independent boards. Ordinary arena archives and replay tools assume native order.

Applying the default salt-zero priority to the 128 recorded control boards would reorder 21,729 originals and change the first responder on 17,391. This includes 3,061 reordered originals that eventually closed. Of 79,083 response prompts, 56,606 would see a different set of preceding respondents. For 9,788, at least one recorded acceptance or counter changes whether it would already be visible. These are mechanical comparisons holding observed actions fixed. They are not counts of changed decisions.

## Does the earlier information actually change a decision?

As a focused check, replay only the 45 off-turn first differences in [the trade audit](V3_TRADE_CASES.md). Stop once just after the original proposal and again before the recorded response. At each point check eligibility, filter the view and history for the actual responder, run each policy without search and validate the resulting action in the reference engine. The actual recorded actions for both policies must reproduce exactly. Only recorded prefix actions are applied.

Eighteen heroes already answered first, 14 answered second and 13 third. **Neither policy changed a response on any of the 27 later prompts when made first.** All 45 disagreements persisted. This weakens the hypothesis that those particular vetoes came from seeing other responses. The sample was selected for policy differences. It cannot establish insensitivity on other offers, price selection by an active proposer, competition between multiple acceptances or the effects of a missing response. Future paired scheduling runs should distinguish those mechanisms before attributing a change in wins to an order advantage.

## Reproduction

Use the [local OpenHex environment](OPENHEX.md), the completed panel1/v3trade copy and the local replay archives. Omit `--probe` to count event sequences without replaying the selected action prefixes.

```sh
PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 python -m evaluations.v3_order --probe
PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 python -m unittest tests.test_v3_order tests.test_v3_restore
```

A synthetic six-action state machine checks that all three schedules still deliver their original per-stream random samples after three mock trade replies. Neither the archive audit nor this test starts a new game between policies.
