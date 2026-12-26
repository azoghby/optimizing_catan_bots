# Auction V3 reproduction check

**Scope.** Import-only discovery on the local Python 3.12.15 and NumPy 2.5.5 environment, using tracked test paths with the development and research import paths separately. The probe blocked writes, network connections and access to training caches. This approximates missing inputs in a fresh clone. It does not validate package installation or execute test methods.

## Test discovery

At `03fb0cf`, development-only discovery failed on missing `openhex` in seven modules under `tests/test_v3_` including `order`, `order_review`, `phase_eval`, `purchase_followup`, `recalibrate`, `restore` and `trade_cases`. With the concurrent import guards in the working tree, V3 discovery returned zero loader errors in both environments. The standard setup still skips reference-dependent coverage. Keep an explicit research check so a missing engine cannot silently disable that coverage.

No checked-in GitHub Actions workflow was present. A future CI check should use full Git history and writable temporary storage. Server imports export historical agents via `versions.py` using `git ls-tree` and `git show`. Six unrelated test modules could not finish importing under the read-only probe because this export creates temporary files. Full-suite results require a normal development run.

For an import-only V3 check after [development setup](DEVELOPMENT.md), run this from the repository root with the documented development `PYTHONPATH`. Repeat after [OpenHex setup](OPENHEX.md) through the pinned reference checkout, isolated engine patch and environment exports. Skip the simulator and hosted commands. Explicitly import `evaluations.hexbridge.local` in the research environment before discovery.

```sh
.venv/bin/python -B - <<'PY'
import unittest
loader = unittest.TestLoader()
suite = loader.discover('tests', pattern='test_v3*.py', top_level_dir='.')
if loader.errors:
    raise SystemExit('\n'.join(loader.errors))
print('Discovered entries including skip placeholders', suite.countTestCases())
PY
```

## Training inputs

- With the patched research environment, `.venv/bin/python -B -m evaluations.v3_loop unused --worlds 8 --dry-run` returned 85 eligible roots and 1,360 planned games from the tracked late labels. No games ran. Even this command imports OpenHex through `v3_arena`.
- A real loop, including the default zero-new-world mode, reconstructs roots from ignored `.local/ladder/v2stress` traces. [V2 stress](V2_STRESS.md) describes generation. Newly generated traces need to pass root checks before pairing with old labels. The tracked labels and frozen weights alone cannot reconstruct the histories.
- The opening model snapshot is tracked. Rebuilding it via `v3_pick` requires completed replay groups under `.local` defined by `goal_v3reply_audit.FOLDERS`. The chronological split takes a maximum completion time over the fit cache, so an empty cache fails before training. Keep a manifest of game IDs, fold membership and content hashes to reproduce the exact split.
- `setup.sh` pins the Catanatron revision and Python minor version, while NumPy is unpinned. The arena fingerprint includes the full Python build and NumPy version. Use a fresh output directory after any runtime or source change. Reproducing a historical fingerprint requires its recorded environment and code revision.
