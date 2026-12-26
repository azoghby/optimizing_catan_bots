# V3 repeated offer experiment

**Test as an isolated challenger.** V2.2 generally avoids identical offers. It can still ask for an extra card in the same negotiation after everyone refused a cheaper deal. Out of 2,892 original offers in the [20 ranked games](AUCTION_V22_RANKED.md), 401 repeated a unanimously rejected price on strictly worse terms for every supplier. All 401 offered the same one card while increasing the request from one to two. Eight still closed directly. A supplier’s refusal is evidence, not proof the next price will fail.

## Intervention

`evaluations.goal_v3retry.Candidate` operates only inside V2.2’s proposal ranking step. Start with the original remaining shortlist. Suppress a price only when a previous original in the current turn meets every condition below.

- Every other seat explicitly rejected that same trade ID and the server closed it as `allRejected`. Silence, duplicate replies, early cancellation and a live counter are insufficient.
- The old price appears in both the filtered message history and the current-turn action history. Only our original proposals, refusals and cancellations may intervene. A counter or acceptance can reveal stock. These and any other event reset the evidence, even if no cards visibly changed hands.
- For each resource the supplier receives no more and gives no less. At least one quantity strictly worsens. Changing ingredients or offering compensation avoids the rule.

V2.2 still checks city funding and uses its existing offer cap. The filter never expands the shortlist. Proven wins, confirmations, responding to other players and handling counters use their original paths. There are no learned weights, identities or dependencies on the adaptive bidder.

## Cached coverage

| Sample | Original offers | Earlier unanimous refusal | Strictly worse | Received a counter | Direct closes | Closes via counter |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 20 ranked V2.2 games | 2,892 | 2,061 | 401 | 8 | 8 | 0 |
| First 30 local V2 stress traces | 3,809 | 2,148 | 319 | 17 | 0 | 2 |

The ranked flags appeared in 19 games. Game 7, a win, contained three direct closes. Game 8, a loss, contained five. These eight deals represent 8 of 63 directly closed one-for-two offers across the ranked archive. Losing them could outweigh time saved even though 393 of the 401 proposals did not close directly.

On the local stress archive, replay V2.2 and the challenger on the same filtered observation at each of the 319 flagged original Sites prompts. The challenger changed 318 actions across this targeted sample. It proposed another price 259 times, ended the turn 48 times and traded with the bank 11 times. These counts cannot establish how many future offers would follow a different choice. Future outcomes enter only descriptive counts after identifying a historical flag.

Next compare paired board wins, successful trades, proposal traffic, response time and timeouts against V2.2. The large fraction of substitutions means one skipped price rarely implies one fewer offer. Compare the adaptive bidder separately before combining them.

## Reproduce

Use the [pinned environment](OPENHEX.md), the original V2.2 ranked replay cache and local V2 stress boards 96230000 through 96230029. The audit replays decisions without entering games.

```sh
python -m evaluations.goal_v3retry_audit
python -m unittest tests.test_v3retry tests.test_v3adapt tests.test_v3trade tests.test_v2bargain tests.test_v2win tests.test_v2threat tests.test_rfinish
```

## Why two suppliers accepted eight retries

All eight deals came from the same two opponents in [game 7](https://openhex.io/games/0cb547ce6b3b4a90) and [game 8](https://openhex.io/games/a55f3528e64c4237). Reconstructing each supplier’s cards from completed public replays distinguishes inventory from willingness. Count one opportunity per supplier with the entire requested bundle at proposal time, including unanswered offers.

| Affordable offers accepted | hexlab-contable-v1 | hexlab-heuristico-v1 | Other seats |
| --- | ---: | ---: | ---: |
| V2.2 retries | 6 / 35 | 2 / 11 | 0 / 471 |
| V2.2 other one-for-two prices | 7 / 74 | 6 / 57 | 45 / 2,281 |
| Earlier 32 complete, departure-free CatanOfflineExpert games, retries | 5 / 55 | 7 / 67 | 3 / 473 |

The two suppliers also accepted more expensive offers in general. The replays cannot distinguish stochastic replies, changing plans or a valuation error. The two opponents shared both V2.2 tables, so these repeated decisions are highly correlated. Test an anonymous exception based on previous premium acceptances before assuming retries always waste time.

The supplier could have kept one more card at the original price in every case. Only trades 151 and 155 in game 8 newly funded a tracked purchase, a development card, and both cheaper offers funded it too. Game 7 trade 44 plausibly reduced discard risk by going from eight cards to seven. Trades 29 and 58 cost the supplier an affordable road and development draw respectively. This fixed-board check includes bank imports, ports and reachable projects, and omits subsequent negotiations and hidden intentions.

Run `python -m evaluations.v3_retry_cases` against the public replay caches under `.local/ladder/live22/replays` and `.local/ladder/live2/replays`. The script uses the three checked-in ranked CSV ledgers. Each recipe gap is printed in order before trading, after the cheaper price and after the executed price. Actual supplier inventories are used only in this retrospective audit.
