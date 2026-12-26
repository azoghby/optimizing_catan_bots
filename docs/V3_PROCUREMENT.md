# Price and Surplus compatibility review

**The two hooks can coexist in local evaluation.** The test-only class inherits Price first and Surplus second. Price checks the move after V2.2 decides. Surplus ranks ordinary first proposals inside V2.2. There is one inherited observer and the incremental cache accepts the class. No combined policy is registered. This review tests particular decisions, not the strength or safety of deploying a combination.

## Three decisions to protect

The records come from [the first 20 V2.2 games](AUCTION_V22_RANKED.md). Each stop is a zero-based event index excluded from the prefix. The archive tests reconstruct the prefix, project the hero's filtered view and event history, reject unfiltered prompts and call the cached seat with search budget zero. They never play the chosen move or continue a game.

| Public replay | Stop | What must survive |
|---|---:|---|
| [Game 1](https://openhex.io/games/fde1f6a6396647eb), White, turn 79 | 3178 | With nine points, White must keep the three-wheat port exchange for brick. The historical next action was the winning settlement. The combined seat returns the bank move even when its proposal rank hook would raise. |
| [Game 2](https://openhex.io/games/57feb5fdb9ae4f93), Orange | 55 | Orange offered wood for wheat on order 6. White countered with sheep for wood on 7. The response must confirm counter 7, with no direct partner field. |
| [Game 9](https://openhex.io/games/370c3a2dcdab49ec), Red, turn 44 | 1174 | V2.2 and Surplus pay four ore for wheat. Price and the combination propose two ore for wheat. Red has five ore, one sheep and one brick, so even the bank route leaves an affordable development draw. No claim that a supplier would agree. |

The restorer omits pending orders. The Game 2 test rebuilds the original and counter from proposals and explicit rejections in the filtered prefix. It also checks a constructed case where only the counter remains. A separate synthetic check gives a counter the exact original price and forces a baseline cancellation. Price cannot convert that into a direct acceptance without the supplier appearing in the acceptance list.

## Boundaries and follow-up

- At Game 1 event 177 White sees Orange steal from Red with no resource identity. Surplus goes from a lower bound of three ore, one sheep and one wood to two ore. Price omits production and grants, so its smaller floor falls to zero. The tests also inject two different theft identities and check that neither affects these lower bounds.
- The bank substitution must fit the **current** export rate, stock and purchase. The Game 9 quoted price fails under a generic three-for-one port, a dedicated ore port or an empty wheat bank. A replacement that saves two export cards at four-for-one saves only one at three-for-one.
- V2.2's proof router runs before ordinary ranking. Price exits at six actual points and on playable Monopoly. Surplus also exits at six actual points. The Game 1 probe checks that a forced bank line reaches neither a repricing nor a new bid.
- These interventions can compete for the same opportunity. A changed first bid can prevent a later bank decision. Price can add an offer when the shared budget permits. A fresh confirmation has no marker proving which policy originated an offer, so Price can revive a canceled ordinary offer that matches its full test. Price requires one eligible supplier at proposal time. Surplus screens every rival. Neither makes an open offer exclusive to the intended supplier.

Keep the single policies as controls in a fresh matched evaluation before ranking this combination. Compare win changes, total proposals, direct and counter fills, bank spend, purchases and decision latency. A cheaper quote by itself establishes no improvement.

## Reproduce

Use the pinned ladder environment. The three archive checks require the public replay cache in `.local/ladder/live22/replays`. Confirm they ran before using these checks as evidence. The portable checks exercise stock, rates, cache and counter boundaries without that cache.

```sh
PYTHONHASHSEED=0 python -m unittest -v tests.test_v3_procurement tests.test_v3price tests.test_v3surplus
```
