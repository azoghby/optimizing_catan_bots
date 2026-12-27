# Where early production comes from

**The leaders regularly traded for production. Auction V2.2 had a higher share of builds with a shortfall after removing trades.** By each seat's twelfth turn, removing domestic exchanges since the end of its previous turn leaves a required input missing on 87 of 184 leader builds (47%) and 25 of 45 Auction builds (56%). This includes cards received while supplying other players.

The largest observed difference was in production builds made before any domestic or bank exchange on that turn. Leaders averaged 94/72 = 1.31 per seat through turn 12, versus Auction's 15/20 = .75. That category can include earlier trading, production rolls, steals and development effects. It cannot establish where every card originated.

## What could still be paid?

Each row counts paid city upgrades and settlements through the indicated own turn. Same-turn columns remove only exchanges while active. Supplier removes domestic trades during opponents' intervening turns. All domestic removes active and supplier exchanges together. Each column tests a separate removal, so totals overlap.

| Cohort | Builds | Same-turn domestic | Same-turn bank or port | Supplier | All domestic | All domestic and bank |
|---|---:|---:|---:|---:|---:|---:|
| Leaders through 6 | 82 | 23 | 10 | 17 | 38 | 44 |
| Auction through 6 | 19 | 8 | 7 | 2 | 10 | 13 |
| Opponents of Auction through 6 | 75 | 20 | 13 | 18 | 33 | 41 |
| Leaders through 12 | 184 | 52 | 43 | 50 | 87 | 115 |
| Auction through 12 | 45 | 18 | 18 | 8 | 25 | 33 |
| Opponents of Auction through 12 | 149 | 40 | 32 | 39 | 68 | 86 |

Merely seeing a trade first overstates its role. Leaders closed a domestic trade earlier that turn on 61 of 184 builds, but only 52 showed a same-turn domestic recipe deficit. For Auction the corresponding counts were 24 and 18.

## Same-turn funding by build

The four right-hand columns partition the builds. Each tests removal of domestic exchanges and bank exchanges separately. “Both” means each removal individually creates a deficit. “Neither” means both individual checks still cover the recipe. Previously carried inventory, including off-turn receipts, stays available in this table.

| Through turn 12 | Builds | Domestic only | Bank only | Both | Neither |
|---|---:|---:|---:|---:|---:|
| Leaders, cities | 69 | 15 | 13 | 3 | 38 |
| Leaders, settlements | 115 | 26 | 19 | 8 | 62 |
| Auction, cities | 19 | 3 | 5 | 2 | 9 |
| Auction, settlements | 26 | 7 | 5 | 6 | 8 |

Across all 72 leader seats, 52/72 = .72 builds per seat relied on same-turn domestic trades, versus 18/20 = .90 for Auction. Testing whether Auction can reach its next settlement or city from existing production and prior supplier trades would address a more specific gap than simply increasing its offer count.

## Reproduction and interpretation

Run `python -m evaluations.v3_funding` in the OpenHex research environment. The script checks the replay ID hashes used in [V3_SHIFT.md](V3_SHIFT.md). It covers 72 leader seats in 39 games plus 20 Auction seats and 60 opposing seats in 20 other games. Counts include terminal purchases and stop when a game ends. They are descriptive and include repeated players, different boards and unequal opportunity to reach turn 12.

The ledger tracks each seat's own initial grants, rolls, purchases, discards, thefts involving that seat, Monopoly, Year of Plenty and executed exchanges, including reversed counteroffer direction. Hidden development identities are ignored. Prior paid roads and development-card purchases consume resources normally. No hypothetical trade or game is executed.

For each purchase, subtract the signed receipts minus payments of the selected exchange stream from the hand immediately before paying. A build counts if a required resource falls below its recipe quantity. Only that recipe is tested. The calculation holds every other recorded action fixed, even when an earlier exchange in a chain would no longer have been possible. It can miss indirect financing of an earlier road or bank payment. It cannot tell whether a player could have rearranged spending or found an alternative price. A single purchase can have multiple funding sources.
