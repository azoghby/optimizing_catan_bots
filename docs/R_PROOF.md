# Testing separated road budgets

The [R33 execution audit](R_CONVERT_AUDIT.md) found that a four-edge line could depend on two mutually exclusive development choices across successive prompts. The [Rproof candidate](../evaluations/goal_rproof.py) keeps the Sites fallback and leaves all off-turn behavior intact. Its source SHA-256 is `7d3e0c95e32dd43df660acdbe1c9351fd2641e3dbe16d326ec5ca771a3284c83`.

When Road Building is playable, the first search masks that single card in a copy of the hero's development flags. It can use at most three paid roads, including after Monopoly or Year of Plenty. If it fails, a second search starts from the free-road prompt that would follow Road Building. It cannot spend a different development card or borrow its resources. Only that second route can depend on a fourth edge. The same check applies to the stock after an offered price, and a funded route from current stock takes precedence over accepting a price.

A second change handles an opponent holding Road while our four roads can become five with one paid connection. A six-card hand may pay for that road and a settlement cutting the holder. This opportunity was missed after playing a development card because the original cheap gate assumed five roads had to be on the board already.

## Execution checks

Use the [research environment](AUCTION_V2.md). The focused tests cover both offer settings, free and paid placements, the four-road cut and the turn on which a development card can first be played.

```sh
python -m unittest tests.test_rproof tests.test_rconvert_review tests.test_rfinish
python -u -m evaluations.r_convert_audit --rproof
python -u -m evaluations.r_convert_audit --rproof --variants 32
```

All 22 focused tests passed. The no-archive fixture converted eight of eight checks across four hands and two offer settings. All actions were freshly selected. None needed ordinary fallback. On the same 20,256 natural late prompts in 200 local OpenHex archives, 171 triggered and all 171 won under reference execution. The 15 extra constrained-clock checks also converted. The original and corrected versions both differed from Sites on 57 initial actions. These figures measure execution on selected decision points. A separate matched game trial is required to measure net winning strength.
