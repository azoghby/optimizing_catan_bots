# Pre-growth second and third draw

**Keep experimental.** On 64 completed V2.2 boards the simple hold changed seven games. The more selective plan changed just one, replacing a draw with an offer for the missing production inputs. This establishes decision reach and legality only. No modified games were played.

## Hypothesis

Through the first six turns, six of seven ranked V2.2 seats that added no production bought at least two development cards before growing. The corresponding count among seats that added production was three of 13. The first group spent 36 ore and wheat on development and none on bank fees. Preserving one purchase's ore and wheat would have covered a city at an observed turn end in only one of 14 openings without a city. Adding back all prior development spending would have covered one in eight of those 14. This arithmetic holds later actions fixed, and grouping by whether growth happened favors players able to grow earlier. It motivates investigating repeated purchases without assuming a causal benefit from delaying them.

## Paired alternatives

Both experimental subclasses run Auction V2.2 first. The first draw always stays with V2.2. On own turns one to six, before the first additional settlement or upgrade, inspect only a recommended second or third development purchase. Reconcile the acting seat's own cards and purchase count using filtered events. Keep all existing tactical safeguards from the production fork, including current affordability, discard exposure, a legal end-turn choice and no playable development action. Also preserve the original decision when two Knights are already played or held in total, when one faces an opposing pair, when a rival could be at eight or more by public card count, or when our actual points exceed four. The rule requires a productive city or direct settlement site, within two missing cards at current rates and without an opponent immediately contesting that site.

- `evaluations.goal_v3second.Candidate` ends the turn at that opportunity, without directing any follow-up.
- `evaluations.goal_v3pivot.Candidate` looks for an exact, equal-count bid that would fund one of those builds. The price uses only spare payments, improves the acting seat's valuation and needs at least one public posterior supplier able to pay in half its samples. Leave confirmation and counter negotiation to the incumbent. Do not add a second proposal on a turn. Otherwise hold only when saving improves the probability of funding a specific recipe by at least one sixth over buying. The four-roll forecast respects shared numbers, ports, bank stock and the first forced discard. Settlement funding must be for a direct site, without borrowing probability from a road extension.

After a small-hand affordable pass with one or two cards purchased, the plan can act through the following own turn. A matching ordinary V2.2 pass is observationally identical and can also activate this follow-up. Recheck current sites and actual legal moves. Take a payable growth route, using a legal bank payment if necessary, or consider a first funding bid. Only an original draw, end or offer may change. A second hold is never requested. An intervening production build, another draw during follow-up, its next turn end, unresolved history or timeout releases control. The forecast gets at most 200 ms of additional budget and a soft 1.1 second total decision ceiling.

## Recorded decision audit

Run `PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 nice -n 15 python -m evaluations.goal_v3pivot`. This checks the completed trade256 comparison and uses the first 64 control boards, seeds 131006000–131006063, with all seats and native fields. It checks the original recorded recommendation at every relevant second or third draw up to turn six and eligible follow-ups through turn seven. Stop at the first growth, third purchase, or once both variants have changed. The check follows only the original actions and never executes a candidate choice.

All 35 examined V2.2 purchases reproduced, 22 second draws and 13 third draws. The simple comparator switched seven to end turn (10.9% of boards). The planned variant changed one of those seven to a proposal (1.6% of boards, seed 131006018, zero-based step 101). Every changed move passed the OpenHex validator. No alternate supplier response or post-hold follow-up is observed. Actual exposure on new boards and the effect of changing subsequent actions remain unknown. The result does not support promoting either rule.

Run `python -m unittest discover -s tests -p test_v3pivot.py` for early purchase eligibility, filtered ledger reconciliation, one-turn expiry, army safeguards, bounded fallback and legal bank and direct upgrades.
