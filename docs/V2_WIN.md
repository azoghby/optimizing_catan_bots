# Auction V2 winning exchanges

[The audit](V2_AUDIT.md#a-reproducible-missed-win) found an accepted trade that Auction cancels because the supplier is on nine points. Taking the price and spending the wood would win immediately. [The research candidate](../evaluations/goal_v2win.py) now confirms that exchange and builds the winning road, even if hand reconstruction has failed. The change is isolated from offline play.

## Decision order

On the acting player's turn, at six to nine actual points in a four-player game to ten, the candidate checks these possibilities before the normal Auction policy.

1. Pay for a win already in hand. If a negotiation is still open, cancel it first. An eligible Knight that claims a winning Largest Army can be played before rolling.
2. Inspect each legal acceptance or counteroffer. Compute the acting player's hand after payment. Confirm a price if that hand pays for the entire winning sequence. The supplier's score cannot veto a win the acting player can take before passing.
3. If a complete public event history supports it, ask for a winning exchange. In at least half the sampled worlds, one opponent must hold the whole requested bundle. This checks supply only. A rival can decline, and the candidate rechecks the actual price at confirmation.
4. Otherwise use Auction. In particular, the override never accepts an offer on another player's turn.

The offer search tries one for one, two for one, two for two and one for two. It skips repeated prices and stops after two distinct opening bids this turn or a lower configured limit. This cap applies only to the extra proposal search. Auction can still negotiate afterward under its existing settings. The extra search defers when Monopoly, Year of Plenty or Road Building can be played.

## What the proof covers

The planner reserves the cost of the whole sequence, using current ports and public bank stock. It imports first and then builds. It checks up to two paid roads, up to two building points and an eligible Knight for Largest Army. It tests all legal first roads and up to 96 distinct pairs using copied board geometry. A road ending at an enemy building cannot continue through it. The building planner handles two cities, a city and a settlement, or two settlements with the distance rule. A Knight is played last when it supplies the remaining points. No steal, development draw, future roll or opponent card identity contributes to the proof.

The next action is recalculated from the refreshed state, including after a trade or import. No plan needs to survive in an agent instance. The board and rules are those of the projected local engine. The bounded search can miss finishes, particularly ones that require acquiring a port partway through the sequence, free roads, a third paid road or cutting an opponent's road with a settlement. A positive result is conditional on the accepted price still being executable and on the adapter matching the server's rules.

## Verification

Run `python -m unittest tests.test_v2win` under the [patched research environment](OPENHEX_RESULTS.md#reproduce-and-resume). The [13 tests](../tests/test_v2win.py) include a nine-point supplier, a counteroffer competing with an acceptance, two port imports, bank exhaustion, private victory points, a newly purchased Knight, a four-point finish, rejected prices, offer limits and a win already funded. The synthetic fixtures inject scores to isolate decisions.

Across the 250 cached validation games, 18,228 active late-game prompts met the replay filter. With no posterior supplied, the override found **589 finishes in 221 games**. Every one reached victory through legal local actions with a fresh actor at each step. The longest took seven actions. The first actions were 280 maritime trades, 112 roads, 90 cities, 79 settlements, 12 confirmations, 12 Knights and four cancellations. The recorded first action differed 146 times. A different move could also win. Several positions occur in the same turn and the archived policies vary, so this is a check on execution, with no estimate of additional wins over Auction.

To reproduce, iterate the archived boards in `evaluations.v22_value.CACHE` with source in `evaluations.v18_corpus.ARCHIVE` and `split_for_seed(seed) == "validation"`. Use `read_trace` and `start_game` from `evaluations.eval_midgame_corpus`. Before each recorded move, call `secure(Candidate(hero), game, game.playable_actions)` if the current seat owns the turn, has at least six actual points and can roll, end the turn or confirm a trade. For a returned action, copy the game, assign an independent Random(274) to the copy and its state, and execute with normal action validation. Recompute with a fresh candidate until the acting seat wins, the proof stops or 16 actions elapse. Replay only the recorded action on the original game. No archived continuation enters the decision.

Median time inside the override was 0.031 ms, p95 6.09 ms, p99 14.92 ms and maximum 37.03 ms in a single process on a shared machine. Skipping road trees that could not be funded reduced p95 from 11.75 ms with unchanged execution counts. These timings omit reconstruction, proposal generation and the fallback policy.

Four further full games used the local OpenHex reference adapter with filtered views, matched streams, three Normal rivals and one hero start per seat. Use `evaluations.hexbridge.local.run(8220400 + i, "expert", i, hero_policy=Candidate, rival_policy=Normal, matched=True)` for i from zero through three. All 4,273 actions completed without a rejected engine action. The last two games exercised four candidate offers, five imports, a city and a settlement. Neither game required the new confirmation override. The hero won those two games and lost the first two. This is an adapter smoke test. Larger head-to-head trials are needed to assess strength. No ranked games were entered.
