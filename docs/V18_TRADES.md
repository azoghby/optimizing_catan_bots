# Predicting trade responses

The offline study asks whether the public history of a particular opponent helps predict their next response to a domestic offer. It predicts rejection, counteroffer or acceptance. An acceptance may still go unconfirmed. The model cannot distinguish unwillingness from an inability to pay.

## Simulator results

We trained two CatBoost classifiers on 270,804 responses in 2,126 archived simulator games. We evaluated them on 31,695 responses from 250 validation games. The remaining test seeds stayed out of both steps. Each game with responses carries equal total weight.

| Features | Three-way log loss | Acceptance Brier error |
| --- | ---: | ---: |
| Offer and public table | 0.90661 | 0.09953 |
| Plus opponent history | 0.88966 | 0.09727 |

Lower values are better for both scores. Validation included 17,455 rejections, 10,618 counters and 3,622 acceptances. These results measure response prediction on offers the older bots actually made. They do not establish whether changing those offers improves game outcomes or whether the predictions transfer to people. The live bot is unchanged.

The table features include the ten resource counts, the bundle sizes, elapsed rolls and both seats’ settlement and city build counts. The second classifier also sees prior acceptance and counter rates for the responder overall and with this proposer, prior response counts, repeated terms and overlap with the responder’s most recent offer within four rolls. History resets each game. Features exclude seat identifiers, current responses, subsequent confirmations, private results and eventual winners. An opponent’s earlier offers can signal their interest even when they were declined.

## Repeat locally

Follow the [v18 setup](V18.md) to prepare CatBoost and the cached simulator traces. Then run

```sh
export PYTHONPATH="$PWD/.local/v18/deps"
.venv/bin/python -m evaluations.v18_trades
```

This reads matched simulator traces from the archive under `.local/midgame-study/cache/`. It uses the same seed split as v18. It writes `table.cbm`, `personal.cbm` and `simulator.json` under `.local/v18/trades/`. Running training again replaces these files. Preserve a copy before changing the experiment.

For an offline candidate, `offer_features(moves, proposer, terms, responders)` returns one feature vector per responder in the supplied order. Use the same seat names throughout, pass the history before the proposed offer, and provide the ten offer counts in engine order. The personal model returns probabilities in rejection, counteroffer, acceptance order. Scoring another player's acceptance is separate from deciding whether the trade benefits the proposer.

## Separate human benchmark

Only use [public move exports](EXPORT.md) that volunteers have chosen to share for this purpose. Store those files privately. After training, score the frozen models with

```sh
.venv/bin/python -m evaluations.v18_trades --human .local/volunteers/*.json
```

This command writes aggregate results to `.local/v18/trades/human.json`. It excludes assisted and unknown games, deduplicates identical move sequences and scores only Red’s responses to bot offers. No human data enters model training. An eligible game may have zero Red responses. Check the game and response counts before interpreting any score. The exports do not include participant identifiers, so multiple games from one person may be present. No volunteer games were used for the simulator results above.
