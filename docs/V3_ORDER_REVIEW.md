# Independent reply-order review

**A later responder can have more information.** The local bridge applies one action at a time and appends each filtered event before asking the next seat. The projected trade includes existing acceptances and counteroffers, and the action log records first replies. In the synthetic theft fixture, Red initially sees two possible hands for Orange. Orange accepting a request for ore leaves only the ore hand feasible. Orange offering wood in a counter leaves only the wood hand feasible. A refusal alone eliminates neither. No cards have moved during these replies.

In the live ladder adapter a same-ID offer can change while the client fetches events. A changed state at preflight restarts the poll with the event cursor preserved. The scripted client saw the new acceptance exactly once before deciding. A response arriving after preflight can still race the decision or submission. Also, the active client waits for three explicit accepts/rejections only while under four seconds and above twelve seconds remaining. Counters do not increment that count. Live clients can therefore see different prefixes or submit concurrently. A public log records the server’s action order and cannot establish which earlier replies each client actually saw.

## Paired scheduling

The native runner moves the proposer last and preserves the other seats’ absolute order. For a single offer from each possible other proposer and all three responders eligible, the counts of first, second and third replies are as follows.

| Hero | First | Second | Third |
| --- | ---: | ---: | ---: |
| Red | 3 | 0 | 0 |
| Blue | 1 | 2 | 0 |
| White | 0 | 2 | 1 |
| Orange | 0 | 0 | 3 |

These are combinatorial counts. Actual exposure depends on who proposes and how often. Four-seat rotation balances assignments. Mixed personalities remain tied to seat, and seeded resistant and novel permutations need not give each personality equal exposure to each reply rank. Both arms get the same seed, seat and field. The arm execution order in `paired` does not rotate responders.

The opt-in wrapper uses the existing runner with a private selector. Import it before substituting the runner, and instantiate it under the arena's Seat patch so the copied globals include the meter. Its shuffle is fixed within a turn, including repeated offers. It uses no game randomness. It preserves eligible subsets, including the active player after the last eligible reply. Different policies can reach different proposal turns and thus different exposure even under matched seeds. A reverse or shuffled schedule measures sensitivity to sequential order only. It cannot model simultaneous decisions, a missed response window, or a proposer closing early.

## Evidence and guardrails

- `python -B -m unittest tests.test_v3_order_review tests.test_v3_order tests.test_v3_stale` passed 13 tests in the reference environment. The independent checks cover 24 seat permutations × 4 proposers × 8 prior-response subsets × 3 schedules, orphan counters, a scripted preflight and filtered theft inference. No gameplay outcomes were examined.
- Keep stress records separate. The wrapper returns `reply_order` and `reply_salt` but the native arena's `checked` does not require matching schedule tags and `v3_restore._actor` assumes native order. Before promotion, bind schedule mode, salt and implementation to the manifest, validate both arms and replay with the same selector.
- `measure` compares predecessor sets. Equal sets can contain differently ordered events. Earlier acceptance or counter evidence can change after reordering, so a changed predecessor set alone is neither a changed decision nor a win-rate effect. The first-response probe is conditional on selected divergent actions and should exclude original proposals.
