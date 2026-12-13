# What happens after an offer?

Across 40 public seeds starting at 938000, frozen v_17 proposed 1,673 deals in self-play. We ran the same boards again with one seat each using the normal, premium, cautious and reluctant [response styles](../evaluations/eval_trade_styles.py), rotating assignments by seed. These variants change acceptance and counteroffers. Later events can diverge between runs. All 80 games finished.

| Observation | Normal | Mixed |
| --- | ---: | ---: |
| Offers | 1,673 | 1,674 |
| Original terms payable by at least one rival | 1,669 | 1,664 |
| Accept / counter / reject responses | 708 / 1,721 / 2,590 | 653 / 1,581 / 2,788 |
| Offers receiving at least one acceptance | 615 | 569 |
| Offers receiving at least one counter | 1,145 | 1,110 |
| All three rivals rejected | 251 | 298 |
| Confirmed original / revised | 591 / 395 | 551 / 380 |
| Cancelled by proposer | 436 | 445 |
| Cancelled despite an affordable reply | 406 | 408 |
| Confirmed, then made any paid purchase that turn | 607 / 986 | 560 / 931 |
| Confirmed, then bought a newly enabled city or settlement | 116 / 122 | 106 / 114 |
| Cancelled when a reply could newly enable a city or settlement | 3 / 406 | 4 / 408 |

Each offer gets three replies. A single offer can receive both an acceptance and a counter. Only confirmation transfers cards. A counter can request cards the proposer lacks. The script uses legal actions to distinguish affordability from willingness after the fact. It passes no extra information to the bots.

A newly enabled purchase means the purchase family was unavailable before the offer and legal immediately after the exchange. A later purchase counts through the end of that turn, even if intervening trades also helped. Multiple deals can precede one purchase. The wider purchase count also includes paid roads and development cards. No claim about intended purpose follows from these counts.

## Seven cancellations to review

Two of the seven proposers eventually made the same type of purchase that turn anyway, one in each condition. For each cancellation we paired the recorded cancellation with the first legal confirmation opening a new city or settlement in engine order. Both branches keep the actual hands and deck so outstanding counteroffers remain feasible. They reset player instances and use matching streams for dice and other randomness. The results condition on a single hidden allocation a real player could not see. Twelve futures per choice are a diagnostic check with high uncertainty.

| Table | Board / offer move | Proposer and partner | Newly available | Cancel wins / 12 | Confirm wins / 12 |
| --- | --- | --- | --- | ---: | ---: |
| Normal | 938016 / 491 | Blue and White | City | 2 | 7 |
| Normal | 938019 / 304 | Orange and Red | City | 0 | 0 |
| Normal | 938025 / 307 | Red and White | Settlement | 0 | 1 |
| Mixed | 938002 / 487 | Blue and White | Settlement | 0 | 0 |
| Mixed | 938009 / 323 | Orange and Blue | City | 4 | 3 |
| Mixed | 938010 / 538 | Blue and Red | Settlement | 3 | 2 |
| Mixed | 938029 / 233 | White and Orange | Settlement | 4 | 4 |

The strongest example is Blue on 938016. Six paired futures favored confirming alone and one favored cancelling alone. The other six positions collectively gave cancelling one extra win. With seven selected positions, there is too little evidence for a general change. For human review, capture what a declined reply lets each side do next, especially when it funds a second exchange or an award. This immediate purchase screen misses those possibilities.

## Reproduce

From the configured repository root with the frozen v_17 tag available, run

```sh
PYTHONPATH=.upstream/catanatron .venv/bin/python -m evaluations.eval_negotiation_outcomes --worlds 12
```

Omit `--worlds 12` to run only the source games. The study verified that enabling the paired checks left the source totals and seven example identifiers unchanged. Move numbers are one-based and identify the proposal, before the replies and cancellation.
