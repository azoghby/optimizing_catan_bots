# R33 Finisher execution review

**Do not claim that the frozen Finisher can never give up a Sites win.** A valid counterexample appears when Road Building and Monopoly are both playable. It is a decision-quality failure. The individual moves were legal.

## How to reproduce

Use the local [OpenHex environment](AUCTION_V2.md) and run the following from the repository root.

```sh
python -m unittest tests.test_rconvert_review
python -u -m evaluations.r_convert_audit
python -u -m evaluations.r_convert_audit --variants 32
```

The tests rebuild the critical geometry from seed 96230155 using legal placements, then inject stocks and hands. They need the local OpenHex rules but no replay archive. The two broader sweeps require all 200 archived filtered v2stress traces. The audit reconstructs compatible hidden inventories and checks that the original seat-filtered view is preserved. For each qualifying first action it creates a fresh production Seat after every step, applies the returned action through the reference rules and passes only the resulting filtered events to the actor. An offer, end of turn, purchase or roll stops verification of a deterministic win. A fallback means neither Finisher nor the previous direct finish detector identified the continuation at that step. Ordinary policy search may still win.

| Local check | Examined | R33 triggers | Won directly | Stops before win |
| --- | ---: | ---: | ---: | ---: |
| Original archive prompts | 20,256 | 171 | 171 | 0 |
| Reduced-clock rechecks on triggers with outstanding prices | 15 | 15 | 15 | 0 |
| Synthetic inventories on 532 late positions | 17,024 | 3,317 | 3,313 | 4 |

In the original archive 57 root choices differed from Sites. No tested action produced a reference engine error. The longest successful lines took 11 actions in the original prompts and 13 in the synthetic sweep. Five synthetic paths needed ordinary fallback, including the four stops. These are targeted stress tests, so the frequencies do not estimate rare errors in real play. The deliberately modified hands in the third row may contradict the archived trade and production history.

## Counterexample

In archive 96230155, frame 318, Orange has seven points, a two-edge longest road, two hidden victory points, Road Building and Monopoly. White holds a five-edge road. The synthetic hands in wood, brick, sheep, wheat, ore order were (2,8,2,2,0), (3,3,8,0,0), (2,2,3,2,3) and (9,2,1,1,0). All four triggered a Monopoly on wood. In the first, second and fourth cases Sites played Road Building and won immediately. Finisher ended its turn instead. Both bought a development card in the third case, with Finisher first playing Monopoly. A different hand at frame 345 showed the same depth gap after Year of Plenty, but recovered via fallback.

This gap also appears with a fully consistent history. Restore frame 317 before Orange rolls, roll a three, pass, then have Red, Blue and White roll eight, six and three respectively and pass. Orange rolls nine. These legal reference actions give Orange (2,6,11,2,0). Reconstructing from the resulting filtered history also reproduced the public position. Sites wins with Road Building and a city. With further offers disabled, R33 plays Monopoly and ends its turn. With offers enabled and all offers refused, it makes speculative offers, buys a development card and ends without a win in the tested continuation. This establishes a missed immediate win, not the result of an actual ranked game.

The problem is that `witness` computes a shared depth from every supply option. Road Building may reach four edges with two free placements. Monopoly can then use that depth to choose a four-paid-road line. On the next prompt no development card remains playable and the paid depth drops to three. The funded line existed, but the bot has forgotten how to complete it.

A minimal candidate restriction is to skip `len(path) - free > 3` in the loop over free-road counts before checking either ordinary or staged payments. An in-memory trial with this guard won all eight self-contained checks across the three hands where Sites converted and the larger consistent-hand recipe under both offer settings. The frozen R33 source is unchanged. A successor still needs fresh validation.

## Other limits

A separate synthetic case in the test module has four roads and a fifth that opens a settlement cutting an opponent's six-edge network. After Year of Plenty or Monopoly the six-card payment is sufficient for the road and settlement, but the gate checks for five roads already placed or the resources to pay for three roads. The fallback policy recovered in those cases. A fixed depth cap alone does not prove that all prompts can reconstruct a winning line. Validate each successive re-projection, including any intermediate bank exchange or accepted trade. Preserve all matched trials and evaluate any successor independently.
