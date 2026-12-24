# Auction and Sites under a simulated OpenHex clock

## Scope

I tested the unmodified Auction and Sites policies through the standard [local reference-engine driver](../evaluations/hexbridge/local.py). This exercise used no hosted games, network requests or real waits. It tests when the bots stop proposing and whether they leave enough time to complete the next move. It cannot estimate actual ladder timeout frequency or ranking.

The [server configuration](https://github.com/bovard/open-hex/blob/ae15139add42f618cdf32b612b25602cb6470735/firebase/functions/config.py) grants 60 seconds per move. The [game manager](https://github.com/bovard/open-hex/blob/ae15139add42f618cdf32b612b25602cb6470735/firebase/functions/services/game_manager.py#L297-L312) keeps the same deadline across player trades. The [ladder client](../evaluations/hexbridge/ladder.py) polls incomplete replies every 700 ms for up to four seconds while more than 12 seconds remain. It disables new active bids below 15 seconds and converts late proposals to passes if fewer than 12 seconds remain after choosing.

## Experimental design

I used eight fresh boards, seeds 8365200 through 8365207. Both policies play the same seat on each board, rotating through all four positions. The first four tables use Normal opponents. The final four use the [transfer field](../evaluations/v2field.py) with a shuffled Auction, wheat-premium trader and moderate dealer. Matched local streams separate dice, development draws and theft randomness. Policy changes can still change when a stream is consumed. An initial two-game smoke test reused the first slow board and is excluded from the totals.

| Profile | Time per request | Delay to complete direct replies | Decision charge | Stop new bids below |
| --- | ---: | ---: | ---: | ---: |
| Slow | 650 ms | 1,400 ms | 150 ms | 15 s |
| Tail | 1,600 ms | 2,100 ms | 150 ms | 15 s |
| Tail with larger reserve | 1,600 ms | 2,100 ms | 150 ms | 34 s |

The request and decision times are deterministic stress inputs. I chose 34 seconds for an additional high-latency comparison before seeing its results. Under the tail assumptions, submitting a proposal costs 1.75 seconds. Checking an open offer, waiting two poll ticks and cancelling costs 11.15 seconds. Each subsequent detached counter costs another 6.55 seconds to reject individually. A normal action costs 4.95 seconds. A sequence with two detached counters can therefore use 30.95 seconds from the permission check. More counters or retries can still exceed the larger reserve.

For each active hero decision the harness charges a state request and events request, plus a second state check for outstanding trades. After a new original offer the slowest reply is assumed to arrive after the first state read. Each extra poll costs 700 ms plus a request. Three direct answers complete the wait. When fewer have answered and a counter remains alongside the original, the client waits up to its four-second limit. Complete poll ticks can overshoot that limit. The local engine serializes the rivals' decisions before handing control back. The clock models the wait but never removes, invents or reorders their answers.

Before calling the normal seat adapter the harness sets its existing offer permission from the time remaining. It charges the decision, applies the client's late-pass rule and charges the full submission request. It resets the clock only after an active hero action outside player trading, including a bank trade. Off-turn counters belong to a different player's clock. A **window** starts from a fresh deadline, contains one or more active hero trade actions and ends at the next non-trade submission. A window is **thin** when under five seconds remain, including expired windows. The deadline test counts a full response time for the POST, so the server could have received some marginal submissions in time. An expired simulated window is logged once and the game continues without strikes, auto-moves or forfeits. Later decisions in such a game are counterfactual.

## Reproduction

Use the [pinned ladder environment](OPENHEX_RESULTS.md) on one process. The optional `instant` profile is a zero-cost control.

```sh
export PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m unittest tests.test_v2clock
python -m evaluations.v2clock --seed 8365200 --games 8 --profiles slow tail tail_guard | python -m evaluations.v2clock --report
```

## Results

All 48 games completed through the local reference engine. Neither bot sent a proposal after receiving the no-offers flag. The 12-second fallback never had to replace a proposal. In this experiment the heaviest actual local decision was 370 ms. The simulation always charges 150 ms, so the same measured host delay cannot itself trigger the reserve.

| Profile | Policy | Active offers | Active deals | Windows | Under 5 s left | Expired | Games with expiry | Minimum left |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Slow | Auction | 736 | 101 | 161 | 9 | 0 | 0/8 | 3.05 s |
| Slow | Sites | 770 | 84 | 180 | 16 | 0 | 0/8 | 1.00 s |
| Tail | Auction | 585 | 84 | 177 | 48 | 26 | 8/8 | −12.00 s |
| Tail | Sites | 473 | 75 | 156 | 34 | 13 | 5/8 | −11.30 s |
| Tail with larger reserve | Auction | 402 | 71 | 174 | 4 | 2 | 2/8 | −3.35 s |
| Tail with larger reserve | Sites | 416 | 60 | 181 | 7 | 1 | 1/8 | −3.35 s |

The larger reserve reduced Sites' expired windows from 13 to one and Auction's from 26 to two. Sites closed 15 fewer active deals and Auction closed 13 fewer. The observed effect includes changes in subsequent play and game length. These eight boards cannot support a statistical claim about win rate. The 15-second tail profile still produced 15 Auction and three Sites expirations against Normal, plus 11 Auction and ten Sites expirations against the transfer opponents. This was not confined to a single field.

### Why 34 seconds can still fail

On seed 8365203 both policies recorded a 3.35-second overrun under the larger reserve. Auction also recorded that overrun on 8365200. The unit test reproduces this margin with one detached counter on the first offer and three on the next. A first proposal, polling, cancellation and one rejection cost 22.65 seconds. The next state and events requests leave 34.15 seconds, just enough to authorize the second proposal. The client then spends 1.75 seconds on the proposal, 11.15 seconds waiting and cancelling, 19.65 seconds rejecting three counters and 4.95 seconds on the next regular action. The simulated clock runs out despite both bids starting above the limit. This is a reconstruction from the timing model, not a captured action trace.

### Recommendation

Measure the elapsed time for state reads, event reads and submissions separately. When close to the deadline, use a conservative recent latency estimate and stop taking individual rejection actions. First evaluate all live prices for immediate wins and other attractive confirmed trades. If none is worth taking, a legal non-trade move closes all outstanding prices in one submission. The [opt-in menu experiment](V2_MENU.md) tests this behavior against the reference engine. The current exercise kept the regular adapter unchanged, so it does not establish the menu's timeout rate.

Before switching clients, compare this approach on a fresh clock simulation with variable request times, changing replies, clock skew, server receipt times and state-refresh retries. Log the first expiration and its action trace. A fixed larger reserve alone still missed deadlines and reduced trading volume.

## Follow-up with the live price list and one-action closure

I repeated the stress exercise on the same development boards with the [opt-in menu adapter](V2_MENU.md). The experiment changes only the measured seat. It gives the chosen policy every live executable price and uses the adapter's one-action closure whenever new offers are disabled. The opponents retain their original adapters. The regular clock mode and hosted client retain their existing behavior.

The bidding threshold is now the higher of the profile's original reserve and the estimated cost of finishing a negotiation plus five seconds. The calculation starts immediately before a bid decision. It covers the proposal POST, a full four-second polling interval rounded up to complete 700 ms plus request ticks, four requests to read and confirm a trade, and three requests to make a subsequent regular move. Three fixed decision charges are included. The resulting reserves are 15.00 seconds for Slow, 22.85 seconds for Tail and 34.00 seconds for Tail with the larger reserve. In the first and third profiles the original threshold is unchanged, which helps isolate the effect of the adapter. The middle profile combines the new adapter and increased reserve.

When the clock stops new bids, the policy still chooses between executable trades. A confirmation clears all prices. If none is selected, the adapter asks for a regular action with new bids disabled, which also closes all standing prices. The clock counts these two cases separately. A cancellation, new bid or isolated rejection at that point fails the run. The ordinary reference engine validates the final submitted action. Local projection and repricing may require two policy calls inside one adapter decision. The simulated cost stays fixed per outer decision.

```sh
python -m unittest tests.test_v2clock tests.test_v2menu
python -m evaluations.v2clock --seed 8365200 --games 8 --profiles slow tail tail_guard --handoff | python -m evaluations.v2clock --report
```

The clock unit tests include 13 request costs from 100 to 4,700 ms around polling boundaries. Starting a bid with exactly the computed reserve left enough time to wait a full poll, confirm and build with at least five seconds to spare in every fixed-cost case. This check assumes no changing replies or retries. It is not a worst-case bound for a network.

### Handoff results

The reference engine accepted every submitted move across all 48 repeat games. None of the 1,018 negotiation windows expired or ended with less than five seconds left. The original runs had 42 expirations among 1,029 windows. The adapter cleared 263 sets of outstanding prices with regular moves and confirmed another 57 trades after disabling new offers. There were no proposals while offers were disabled and no forced passes from the 12-second check.

| Profile | Policy | Active offers | Active deals | Windows | One-action clearances | Late confirmations | Minimum left |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Slow | Auction | 736 | 101 | 161 | 28 | 5 | 6.50 s |
| Slow | Sites | 770 | 84 | 180 | 41 | 7 | 6.50 s |
| Tail | Auction | 481 | 73 | 163 | 44 | 8 | 8.35 s |
| Tail | Sites | 440 | 64 | 159 | 37 | 8 | 9.05 s |
| Tail with larger reserve | Auction | 402 | 71 | 174 | 50 | 13 | 16.30 s |
| Tail with larger reserve | Sites | 416 | 60 | 181 | 63 | 16 | 16.30 s |

At the two unchanged thresholds, all 32 paired games retained the same original offer count, active deal count, negotiation window count and hero win indicator. Together those games sent 329 fewer player trade actions. This is useful evidence that avoiding repeated rejections saved time without sacrificing deals in these fixtures. The timing model charged 150 ms per decision, while the highest measured local decision was 481 ms.

Under Tail, both policies closed 11 fewer deals compared with the original 15-second runs. Against the 34-second handoff threshold, the 22.85-second handoff preserved four more Sites deals and two more Auction deals. Changing the threshold can change the whole game, so that difference is descriptive.

**Keep the handoff opt-in until testing changing network conditions.** It materially improved headroom on this stress set. The largest remaining limitation is that the decision rule knew the fixed simulated request cost in advance. For an actual client, estimate high-percentile request times from prior responses, reserve time for a stale-state refresh and retry, and test with out-of-order replies and sudden latency increases. No ladder integration or promotion is implied by these results.
