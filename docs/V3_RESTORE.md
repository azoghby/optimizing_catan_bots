# Recover a filtered decision from a completed paired board

[evaluations.v3_restore](../evaluations/v3_restore.py) admits only a hero's **first different action** on its own turn or in a pending off-turn trade reply on a finished local comparison. The returned [Decision](../evaluations/r_actionlearn.py) is an in-memory research input. It contains the observer's private hand, so do not commit it or share it as a public replay. The command prints counts and source lineage only.

## Reproduce

Use the [patched local engine](OPENHEX.md) and an existing, completed comparison directory. A shared-control panel takes the challenger subdirectory that contains its final report. An ordinary two-policy arena takes the arena directory. Never point the collector at the raw games folder. Neither command continues a game.

```sh
PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 python -m unittest tests.test_v3_restore
PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 python -m evaluations.v3_restore .local/v3/learning128 --seed 131004000 --step 172
PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 python -m evaluations.v3_restore .local/v3/learning128
```

The reusable API loads and validates the archive once. A step is a zero-based index in the complete action trace across all seats, including setup and trade responses. The archive's step map identifies first hero differences. A map entry can still fail the additional decision checks.

```python
from evaluations.v3_restore import Archive

archive = Archive(".local/v3/learning128")
step = archive.steps[131004000]
root = archive.decision(131004000, step)
```

A wrong step or incompatible replay raises an exception. Do not substitute a nearby decision. The control action precedes the challenger action in `root.moves`. The index is the board's offset from the manifest start and the prompt is the global trace step. Keep archive lineage with any derived results because offsets repeat between experiments. The neutral logit and empty feature tuple are placeholders for action-pair continuation code. They cannot train the original purchase contrast without a separate feature calculation.

## Checks

1. Require a completed manifest and final result before opening pair records. Reject source-drift markers and incomplete comparison metadata. Reproduce the arena report and assignment grid, action digests and market counts. The shared-control reader also reproduces its changes file. Reject unmatched geometry and missing historical policy or bridge sources.
2. Replay the two archived action prefixes independently with the original simulator scheduling and its matched dice, purchase and theft streams. Only recorded actions strictly before the requested step execute. Check every actor, turn and action. A seed belongs to the simulator only. The policies receive neither it nor the simulator's hidden state. JSON serialization had sorted trade object keys, so restore the adapter's canonical wood, brick, sheep, wheat, ore insertion order before decoding proposals. The reference engine samples theft by hand insertion order. Without that correction, the prefix on seed 131004000 diverged before action 146.
3. Stop at the requested root. Require the hero to be the next scheduled seat and validate the observed action without executing it. Compare the initial boards, filtered current views and complete seat-filtered event prefixes. Reject undealt card identities, opposing inventories, private card purchases and uninvolved theft identities.
4. Reconstruct a separate compatible simulator assignment with [the existing filtered-state restorer](../evaluations/r_convert_audit.py) and a fixed, independent seed. Filter again and require the exact same history and view. Validate both root actions in this second assignment. The original assignment and the reconstructed world remain local to the validator.
5. Require each named policy to return its recorded action from that same filtered prefix, with rollout search disabled. The original arena could use search. If a particular decision requires a search override, this collector deliberately rejects it. No branch outcome or observed future draw is used to recover the decision.

The manifest's Git revision and historical arena fingerprint are recorded alongside the current runtime fingerprint. Both policy entry files and the local bridge, projection and observation-cache sources must match the recorded Git revision byte for byte. The wider fingerprints can differ after adding research tools. A verified decision is a local reproduction under the reported runtime, not proof that every historical dependency was identical. Original traces stored actions and board identities, without a separately signed snapshot of the original filtered hand. Agreement across the two prefix replays, the independent resampling and the policy choices is the available check.

## Result

The completed `learning128` comparison used `v3adaptpop` and `v3adapt` on seeds 131004000–131004127, revision `62e083fedbd60f3cb36803e6f8678a49d7c085af`, arena digest `a8fb9e7a94d5cbf59cd32b21a74152eddb6e289ac167e3d2275927fa8ed63908`. All **128 of 128** first differences were hero proposal pairs and passed every check. The prefix checks took about 42 seconds on one worker after archive preflight. There were no additional games or continuations.

This reconstruction is stronger than the [action-only hand bounds](V3_PURCHASE_FOLLOWUP.md). That earlier diagnostic intentionally used no historical RNG streams. It remains useful when the exact simulator configuration is unavailable. The collector requires trusted local arena provenance and should not be used to infer hidden hands in public matches.

## Pending trade replies

Schema 2 also supports a scheduled accept, reject or counter on a rival's turn. It excludes off-turn discards, unscheduled responders and non-trade actions. Do not pass a responder decision to the older own-turn-only restorer. For simulator use only, call `restore_observer(root.board, root.view, root.events, seed, hero=root.hero, simulator_history=True)`. The returned pair contains a simulator state and complete sampled history. Filter both for each seat before invoking any policy.

This adapter conditions on the actual observer's hand and history. It preserves the active player's identity, reconstructs their fresh development cards from the sampled draws since the last turn end, and rejects assignments that would already have ended the game for the active seat. Up to 64 assignments are attempted with distinct deterministic seeds. It checks the observation, scheduler and filtered events again. The existing sampler conditions on public resource movements and development plays. It does not model the likelihood of every prior move or check every hypothetical earlier victory. These are compatible sampled worlds, not recovered opponent hands.

The [trade-case audit](V3_TRADE_CASES.md) applies these checks to both own-turn confirmations and off-turn replies in the completed V3trade panel.
