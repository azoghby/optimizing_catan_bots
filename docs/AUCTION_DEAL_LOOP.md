# Learning when to confirm a trade

**Keep ranked Auction V2.2 unchanged.** This offline experiment estimates how often canceling an accepted offer will turn a loss into a win, with both players free to negotiate again. It does not block all future trades with that player.

## What happened

| Panel | Eligible decisions | Later decisions | Paired futures evaluated | V2.2 wins | Learned wins | Gains / losses |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| First eligible offer from turn 20 | 199 | 159 | 318 | 110 | 105 | 16 / 21 |
| First eligible offer from turn 20 with partner showing 7+ points | 85 | 68 | 136 | 50 | 54 | 12 / 8 |

In the general panel the learned rule canceled 67 of 159 offers, losing 1.57 percentage points. Its descriptive 95% bootstrap interval was −5.35 to +2.20 points. Only three original decisions had a partner showing seven or more points. This motivated a second, exploratory panel on the same archive, with different simulation seeds. The two panels overlap and must not be pooled.

In the second panel the rule canceled 41 of 68 offers and gained 2.94 points (−3.68 to +9.56). Always canceling won 53 of the same 136 futures. The learned rule won just one more, and lost three net wins in the final batch. We need fresh boards and more than two simulated futures per decision to distinguish skill from noise. Neither panel estimates a full-game ranked win rate.

## Protocol

Use 200 complete local V2 stress traces in seed order, beginning at 96230000. Exclude the incomplete archive file. From the archived seat's filtered prefix, ask V2.2 what it would do on the active player's turn after another player accepts its original offer. Retain at most one direct confirmation per board. Counteroffers, incoming offers and prices never accepted fall outside this sample. These are historical positions reached by other policies.

Reconstruct compatible hidden cards from the prefix and assert that filtering reproduces the hero observation. Fork at the decision. Execute the exact confirmation or cancel that original trade. V2.2 continues both branches with matched dice, deck and theft streams, one future against Normal and one against Mixed. All seats see only their own observations. The two panels ran 1,136 full continuations, including the initial training batches. A sampled future is a possible outcome, not an observed consequence.

Fit a ridge model to each decision's average win difference, retaining ties. Features include payment and receipt, the change in cards needed for different purchases, relative points, public opposing hand size and proximity to Longest Road. No hidden opposing holdings enter the features. Divide the archive into consecutive blocks of 40 boards. Start with the first block, fit using only preceding blocks, predict the next block, then add it to training. Use fixed penalty 32 after training-only scaling and switch only above a predicted 2.5-point gain. Outputs record the training digest, weights and switches. The final full-data model is untested. Bootstrap intervals resample decision averages, keeping both futures together. They describe these observed decisions and do not include model refitting uncertainty.

## Repeat locally

With the [pinned environment](OPENHEX.md#ranked-auction-v21) and activated virtual environment, score the included data without network access.

```sh
python -m evaluations.r_dealloop evaluations/deal_data/general.jsonl
python -m evaluations.r_dealloop evaluations/deal_data/late.jsonl
python -m unittest tests.test_r_dealloop tests.test_r_actionlearn
```

Regeneration requires the original local traces in .local/ladder/v2stress and fresh output paths. Keep PYTHONHASHSEED=0 and OPENBLAS_NUM_THREADS=1. Timing-sensitive searches can vary under load.

```sh
python -m evaluations.r_dealloop .local/ladder/new-general.jsonl --generate --workers 6
python -m evaluations.r_dealloop .local/ladder/new-late.jsonl --generate --late --workers 6
```

Next, estimate whether the buyer can occupy a specific open intersection, capture an award or buy a city after receiving the cards. Compare that model against V2.2 and a simple cancellation rule on a separate set of boards, with extra futures for disputed choices. Include cases where we can finish immediately. Test opening resource concentration and expensive bank conversions separately, since a trade rule cannot undo a poor opening.
