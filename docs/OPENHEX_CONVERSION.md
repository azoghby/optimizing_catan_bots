# Trading before a port or Monopoly

Two ranked losses to theoryv1 suggest comparing a trade with the best sequence available by the end of this turn. The first replay contains a reproducible alternative for Expert. The second shows a tactic we could use as the active player.

## Blue gave away the sheep it could have exchanged at its next port

In [game 47648e42196a4056](https://openhex.io/games/47648e42196a4056), Blue finished with seven. On roll 29, Expert held five wood, three sheep and four wheat. Blue already had a general port and a road to the vacant sheep port at (2, −2, 2). The bank had 19 brick and 16 ore.

| Step | Recorded line | Alternative |
| --- | --- | --- |
| 1 | Take White's counteroffer #133, two sheep for one ore | Exchange three wood for one brick |
| 2 | Exchange three wood for one brick | Settle the sheep port |
| 3 | Settle the sheep port | Exchange two sheep for one ore |
| Blue's remaining hand | One wood, three wheat, one ore | One wood, three wheat, one ore |
| White's remaining hand | Two sheep, three wheat, one ore | Three wheat, two ore |

I reconstructed the pieces, hands and bank after event 634 (zero-based) and ran all three alternative actions through the [reference engine](https://github.com/bovard/open-hex/blob/ae15139add42f618cdf32b612b25602cb6470735/firebase/functions/openhex/engine.py). All passed validation. The first bank exchange also closes any pending counteroffer. Blue's hand, development cards and board position match the recorded turn end. The bank and White's hand differ.

White spent a sheep on a development card next turn, then exchanged its other sheep with Red for ore and used its general port to obtain another sheep for a second purchase. White could have negotiated differently or used its port without Blue's help. The inference is that the counteroffer gave Blue no immediate advantage over the port line. It does not prove a different winner. Blue later lost Longest Road to a nine-edge connection on roll 56. Extending seven to eight on 53 would still have fallen short.

**Test first.** The existing `bank_equivalent` check in `bots/bot.py` prices current ports. For confirmations on our turn where the payment contains a pair, look for a reachable matching port. Reserve the settlement cost and the pair, allow one existing bank conversion, then validate access, supply and the final exchange. Prefer the independent line if it achieves the same board and hand and the rival gains useful access. Carry the plan across actions or the bot may decline the trade and spend the cards elsewhere. Compare with a blocked site, an empty ore bank, a payment consuming the last sheep needed to settle, a winning offer, and a deal that removes a rival's critical resource. Measure how often the two paths actually tie.

## Red sold ore before playing Monopoly

In [game d59a0f00d5b743ed](https://openhex.io/games/d59a0f00d5b743ed), White finished with five. Expert's two brick for an ore on roll 9 supplied both brick for Red's road and settlement on the 8 ore brick port. Both other players had declined that price. Red used the port on 13. White's two exchanges on 9 also helped fund its own city on 10 after a favorable roll. Test a one-brick counteroffer and model the risk of losing that city timing.

On roll 21 Red held six ore, five sheep and two wheat, plus a development card from 17. Red gave Blue three ore for brick and wheat (#93), then Orange three ore for two sheep (#97). White accepted #94 for two ore but the offer was cancelled. White actually gave Red one sheep for a brick (#98). Red played Monopoly and took 13 ore, including White's two previously held ore, Blue's three and Orange's eight. Six were ore Red had just sold.

| Red's hand after Monopoly | Can fund one city plus three development cards? |
| --- | --- |
| Immediate play with no trades, 13 ore, five sheep, two wheat | No. After reserving six ore and three sheep, seven ore and two sheep buy only one of three missing wheat at 4 for 1. |
| Only #93 and #97, 13 ore, seven sheep, three wheat, one brick | Yes. Four sheep and four ore buy the two missing wheat. |
| All three deals, 13 ore, eight sheep, three wheat | Yes. Red bought the city and three cards, retaining one sheep and three ore. |

Red had brick and wood ports. Neither improved those wheat conversions. Refusing White's #98 alone would still have allowed the entire buying sequence. Red took Largest Army before roll 33 and won with a city on 37. The play increased buying capacity. Card identities, future rolls and eventual victory were uncertain.

In the [100 retained public replays](OPENHEX_COMPETITION.md), I counted 148 Monopoly plays across all seats. In 11 the active player had already transferred that resource to another player by a completed domestic trade on the same turn. Count once per Monopoly, reset on turn end and inspect both sides of each execution. [Another theoryv1 game](https://openhex.io/games/3218543055a24830) shows Orange exchanging three wheat for two sheep on #159 then collecting ten wheat. The pattern is real but infrequent. Intent cannot be inferred from action order alone.

**Test next.** When a playable Monopoly is already a strong move, compare playing immediately with selling up to three of that resource for a missing input and then playing it. Use public bank totals and our hand to estimate the available quantity. Recheck after every execution, stop on a declined price or a deadline, and preserve immediate wins. As a responder, test a modest risk adjustment for a second unusually generous offer of the same resource after a completed sale and with a playable hidden card. Existing `monopoly_loss` ignores receipts under three. White's cancelled #94 would be a useful probe, though changing its answer would not change the recorded transaction. Validate against normal sales and measure lost opportunities.

## Audit boundary

For each replay, start hands at zero. Add setup grants, production and stolen cards, subtract discards, thefts and build costs, and apply bank exchanges, executed trades and Monopoly transfers. Count dice events to index turns. A Knight played before the next roll belongs to the new turn. Replay-only observations above describe what happened. Live decisions must use seat-visible evidence and uncertainty about unknown cards. Neither loss estimates a win-rate effect. Both need paired tests against varied negotiating styles.
