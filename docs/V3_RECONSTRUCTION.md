# Independent audit of V3 trade continuations

**The two arms share a compatible sampled position in the cases checked.** The main uncertainty is how often different legal hidden hands should occur. Treat the results as conditional on the reconstruction model. Use full games on unseen boards to validate any promoted policy.

## What reaches each policy

[V3 Loop](../evaluations/v3_loop.py) reconstructs an active player's confirmation prompt from the archived state and event prefix through that prompt. It freezes the two moves and features before drawing a world. When `worlds=0`, it reads archived labels instead. That mode provides no new reconstruction evidence.

[The paired runner](../evaluations/r_actionlearn.py) calls [restore](../evaluations/r_convert_audit.py) once per root and world. Each arm receives a separate deep copy of that state. The simulator re-filters the completed prefix for each seat. The hero must see the original events and view, and must act first. The two interventions are confirm and cancel. Later actions use the same specified hero policy and opponent field. Dice, draws and theft use matched streams by event order. Different actions can change who draws a card or which hand is robbed.

## Checks without playing continuations

I checked worlds 0–3 on four saved late-panel roots, with seed `130100000 + 100 × index + world`. Each original board, view and prefix matched the stored root and trial digests. All 16 reconstructions reproduced the hero's filtered view and events. Player hands plus bank summed to 19 per resource, and held, played and undealt cards matched the standard deck. I independently tracked old and fresh development cards through the event stream. Every public play had an older copy. The reference validator accepted all 32 entry actions.

| Stress seed | Prompt | Hidden thefts | Discard events | Hero's fresh card | Distinct completed prefixes out of four |
| --- | ---: | ---: | ---: | --- | ---: |
| 96230001 | 347 | 9 | 3 | None | 4 |
| 96230019 | 345 | 10 | 0 | Road Building | 3 |
| 96230023 | 249 | 6 | 4 | Knight | 2 |
| 96230027 | 264 | 11 | 8 | None | 4 |

Repeated hidden assignments are possible even with different seeds. Their future random draws can still differ. Keep all worlds from one board together for splitting and uncertainty estimates.

At an intermediate checkpoint the local `late8` directory had 22 root files and 167 saved paired records. Roots 44 and 54 were incomplete, with six and one records respectively. No per-root failure journals were present. The batch was still accumulating files. These counts describe a work-in-progress check, not finished coverage. The collector writes a trial only after both arms return, journals exceptions from the paired runner and requires a complete outcome grid. A process interruption or failure before that call can leave partial roots without a journal. Reconcile the manifest and completed records before scoring.

## Constraints and remaining bias

- [Resource replay](../evaluations/r_position.py) uses weighted hidden theft branches and later public payments, offers, accepts, exact Monopoly collections and visible thefts to restrict earlier allocations. Paths reaching identical hands share future inventory constraints. One sampled representative history survives each merge. The current reference filter exposes discarded resource identities, so discards debit the specific cards. This relies on the supplied valid event stream. It does not independently referee the original discard prompt or infer the player's likelihood of choosing that discard.
- Public development plays consume an eligible earlier-turn purchase slot from that player. The hero's own known draws stay fixed. Remaining faces are sampled without replacement. Assignments implying ten points at a prior turn end are rejected, with up to 512 attempts. The active hero's fresh-card flags come from the original filtered view. The engine clears a player's fresh cards when that player ends their turn. This assumption is appropriate for these active-seat trade roots. Recheck it before using the same helper for off-turn decisions.
- **A compatible assignment can have the wrong weight.** Consider two earlier hidden draws, one public Knight play and no other deck information. Reserving one Knight for the play leaves a 13/24 chance of another Knight. Conditioning a shuffled deck only on at least one Knight gives 91/245, from 91 two-Knight pairs among 245 pairs containing a Knight. A real opponent's choice to play also carries information. Neither probability is automatically calibrated to that behavior. The sampler can distort a decision that depends on further Knight pressure even when the same hand is used in both arms.
- A matched comparison reduces noise from different starting hands. It cannot correct a prior that systematically overweights hands where one choice works better. Evaluate sensitive decisions under a second prior and group by board. Record the sampler version and a digest of each sampled starting state and completed prefix for reproducibility. The current trial root hash covers the input observation. It omits the sampled hidden assignment.

## Regression coverage

Run `python -m unittest tests.test_v3_reconstruction` in the patched OpenHex environment. Four tests passed. The archive-dependent test intercepts both continuation calls before any game runs, checks all four seat prefixes, validates both first actions and mutates the first arm's state to check isolation. It skips if the original Sites archive is unavailable. The synthetic tests exercise discard constraints, same-turn purchase restrictions and an impossible earlier win.
