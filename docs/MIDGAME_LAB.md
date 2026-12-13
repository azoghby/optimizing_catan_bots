# What happened after v_12 stalled?

On board 322049, Red had six points and a playable Year of Plenty. White had seven points and a road to the 6 ore / 2 wheat intersection on the ore port. Red could reach it by paying for one road. Frozen v_12 bought a development card.

Forcing Red to build road 23–52 first changed the rest of the turn. Red used Year of Plenty for wood and brick and settled on the port. In one recorded continuation it also upgraded the new settlement immediately. The first road took the site in all 96 fresh continuations.

The working challenger chose road 23–52 through its ordinary decision entry point when replayed against this frozen position.

On board 322052, White led 4–2–2–2. Its only resource cards were a wood and a brick. White could spend both on a road toward the 11 wood / 10 ore / 3 ore site already reachable by Orange. Holding built up production sooner and left a similar chance of taking that particular site.

| Position and forced first move | Captured the site | Built a city or settlement within four own turns | Won the game |
| --- | ---: | ---: | ---: |
| Red, buy a development card (v_12) | 3/96 | 23/96 | 39/96 |
| Red, road 23–52 | 96/96 | 96/96 | 49/96 |
| Red, end turn | 13/96 | 20/96 | 26/96 |
| White, road 2–9 (v_12) | 42/96 | 69/96 | 52/96 |
| White, end turn | 40/96 | 84/96 | 56/96 |

When a rival can settle a valuable site, test whether the bot can actually secure it this turn. Include playable development cards and resources left after the road. On the second board the road still served a purpose, but the first eight simulations made holding look much better at winning the site than the larger sample supported. These are case studies with one frozen hidden position per board.

## How the positions were chosen

The evaluator plays four frozen v_12 seats. It considers decisions at four through seven actual points, known to the acting player. It keeps the first eligible decision followed by three of that player's turn endings without a settlement or city. A build resets that seat's pending example. At most one mature example enters per board.

Each position has its observed first action and up to two alternatives. Alternatives come from the frozen bot acting on a restricted menu of affordable roads, settlements, cities or development cards, with one choice per category. Ending the turn is included when space permits. This is a shortlist, and excludes many possible domestic offers or card plays as first moves. After the forced action, all four seats resume ordinary v_12 play.

The first screen found 31 stalls on 32 boards and completed 396 continuations. In 18 positions where both buying a card and holding were options, buying won 42/108 and holding won 39/108. Holding produced a settlement or city in the opening four-turn window 67/108 times against 55/108 for buying. Restricting a second search to sites a rival could already settle found two stalls in 64 boards, played 40 continuations, and supplied the positions above. Their 480 follow-up continuations used fresh chance seeds.

Every branch keeps the starting board, hands and held development cards fixed. It reshuffles the remaining development deck and uses paired future dice on a separate random stream. Branches share the same dice even if one branch steals more often. Hidden state is used to execute the game; the chooser still receives its ordinary information. Delay is the number of the actor's turn endings before its first settlement or city, capped at four, including when the game ends first. Capture credits the eventual owner of the single highest-production intersection already reachable by a rival and reachable by the actor now or after one proposed road.

## Buying a card when only one resource is missing for a city

The targeted stall sample found eight qualifying positions in 64 games. A city piece and an upgradeable settlement were available. The hand could buy a development card and lacked exactly one ore or wheat for a city. Buying won 23/64 continuations and ending the turn won 15/64. The automatic follow-up remained v_12 in both branches.

A prospective check screened 48 independent boards. It picked the first eligible position *before observing subsequent turns*, regardless of whether the seat eventually stalled. On the 37 matching boards, buying won 95/296 against 77/296 for holding. The paired gain was 6.1 percentage points (board-bootstrap 95% interval +2.0 to +10.5). Holding purchased a settlement or city within the four-turn window in 241/296 continuations against 214/296 for buying. Mean capped delay was 1.77 own turn endings for holding and 2.02 for buying.

An exploratory split compares the actor's known points with its strongest rival's visible score. In the 21 positions where the actor trailed, buying won 37/168 against 30/168 for holding. In the 16 tied or leading positions, buying won 58/128 against 47/128. Both differences favor buying. These small subgroups supply no basis for reserving the card purchase exclusively for losing seats.

There were other viable moves. In 19 of these positions v_12 proposed a domestic trade. Forcing the offer won 46/152 against 33/152 for ending the turn. The evidence favors comparing all three choices when possible. A faster city or settlement by itself did not predict which choice gave the actor the best winning chance. These findings cover frozen v_12's opponents and follow-up decisions; whether the same opportunities arise against different trading styles is an open question.

All 1,900 end-to-end continuations finished across the two untargeted/contested discovery screens, the city-focused screen, and both follow-ups.

## Reproduce

From a full clone with the v_12 tag, after setup:

```sh
export PYTHONPATH="$PWD/.upstream/catanatron" PYTHONHASHSEED=0
.venv/bin/python -m evaluations.eval_midgame_stalls --start 320000 --boards 32 --repeats 6
.venv/bin/python -m evaluations.eval_midgame_stalls --start 321000 --boards 64 --repeats 8 --focus city
.venv/bin/python -m evaluations.eval_midgame_stalls --start 322000 --boards 64 --repeats 8 --focus site
.venv/bin/python -m evaluations.eval_midgame_stalls --start 322049 --boards 4 --repeats 96 --chance-start 200 --focus site
.venv/bin/python -m evaluations.eval_midgame_stalls --start 323000 --boards 48 --repeats 8 --stall-turns 0 --focus city
```

Add `--challenger working` or a Git tag to see how that version would act on each original v_12 state. The branch outcomes continue to measure the first decision with frozen v_12 follow-up play.
