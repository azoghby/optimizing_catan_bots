# What happens if the bot takes the other move?

On public board 823010, move 86, v_17 bought a development card. Trading four wheat for wood looked better at first. The trade won all six simulated futures, while the card won four. With 48 fresh futures, the card won 40 times and the trade won 31. Changing the bot on the strength of the first six games would have taught it the wrong lesson for this position.

## Try the experiment

After running setup, use the repository root. Both runs generate their own games. No saved practice games or external services are required.

```sh
./self-review.sh --revision v_17 --seed 823000 --games 12 --positions 2 --screen-worlds 6 --verify-worlds 48 --finalists 4
./self-review.sh --revision v_17 --seed 824000 --games 24 --positions 2 --screen-worlds 6 --verify-worlds 96 --finalists 4
```

Each source game plays to a winner. We sample turns when the seat has three through eight points, has rolled, and can afford at least one legal build or development purchase. The recorded action competes with representative legal alternatives. Each comparison shares plausible concealed hands, future dice, deck order and opponent policies between moves. Opponents respond to the board that actually results. A fresh set of simulated futures tests the largest apparent gains, with a Holm correction across the alternatives that reach this stage.

The first run found 690 eligible decisions, sampled 24, and played 870 continuations. None of the four finalists cleared the corrected significance threshold. Six futures are enough to suggest a question. Even 48 can leave the decision unresolved. The comparison estimates the value of one move followed by the fixed continuation policies. Human negotiations and plans that require several different follow-up moves can produce different outcomes.

The second run found 1,448 eligible choices and played 1,728 continuations from 48 sampled positions. One of four finalists held up. On board 824003, move 353, Red had four brick, two sheep, one wheat and one ore, and was tied with a rival on two played Knights. Red offered its only ore for another brick. Buying development instead won 18 of 96 fresh futures versus four for the offer. Buying alone won 16 matched pairs and offering alone won two (adjusted one-sided p = .0026). This is a specific case to investigate when improving trade selection. Run `./practice-turn.sh --example army --seed 42` to take Red’s turn.

To review your latest finished game, run `./review.sh --scan`. To play a specific decision twice yourself, run `./practice-turn.sh GAME_ID MOVE --seed 42` twice and open both URLs. Each copy has its own save. The [project guide](DEVELOPMENT.md) includes a featured public position you can try immediately.

## Should a bot buy development before trading with the bank?

Suppose the bot can afford a development card, or it can spend its surplus at the bank to fund a city. On 390 archived decisions, an experimental policy bought the card where v_17 made the exchange. In 140 of those cases v_17 bought a development card on its very next decision anyway. The early purchase can preserve four cards for a later turn.

We selected one changed decision per board across 64 boards, excluding boards from the earlier study. In 16 paired worlds per board, the immediate purchase won 445 of 1,024 futures versus 354 for the exchange. That is a gain of 8.9 percentage points (paired 95% board-bootstrap interval 5.8 to 12.2). On board 564156, move 323, buying won 15 of 64 additional futures versus six after giving the bank four wood for ore. The seat had already played two Knights and faced an opponent on eight points.

We also ran 360 fresh boards across rotated seats and three mixes of opponents. Each board played out with the experimental bot, v_17 and v_16. All 1,080 games finished. Each version won 96. The experimental bot and v_17 recorded identical win/loss outcomes board by board. The candidate took at most 14.9 ms at the 95th percentile. The rule remains opt-in while we look for gains that carry through to whole games.

To reproduce the whole-game comparison after setup, run from the repository root:

```sh
PYTHONPATH=.upstream/catanatron .venv/bin/python -m evaluations.eval_midgame_gate --candidate 07d50fa --module bank_city_candidate --references v_16 v_17 --start 815400
```
