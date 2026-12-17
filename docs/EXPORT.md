# Optional game logs for research

When a browser game ends, select **Export moves** beside **Give feedback**. Read the disclosure, check the box and choose **Download JSON**. The permission applies to this file if you decide to share it for bot training or evaluation. Closing the dialog clears the checkbox. Ordinary feedback is separate.

The download stays on your device. Review the file before sharing it privately with the researcher. The board and sequence of moves can identify a particular game to someone familiar with it. Keep received logs under the ignored `.local/` directory.

## Reading the file

`practice-moves.json` is a public activity log. The format marker is `practice-public-moves-v1`.

- `rules`, `seats`, `tiles` and `nodes` describe the table and how to locate pieces.
- `moves` contains ordered triples of seat, action and public argument. A roll includes both dice. A robber move includes its destination and victim. Trade terms use wood, brick, sheep, wheat and ore counts in engine order.
- `bot_mode` records the selected opponent strategy. Older logs can omit it.
- `winner` is a seat color. `red_assisted` is `yes`, `no` or `unknown`. Use only `no` games when attributing Red's actions to a human. An assisted game has no per-move controller record.

The export omits hands, development draws, stolen and discarded resource identities, deck order, seed, game ID, notes and feedback answers. Some actions have a null argument. Public actions can still reveal information about holdings. These files support analysis of trade responses, openings and other visible choices. Exact hidden-state replay and legal alternative reconstruction require additional information. Keep all decisions from one game together when splitting data for evaluation.
