# Browser practice

[Play now](https://azoghby.github.io/optimizing_catan_bots/practice.html)

The first visit fetches the static game and Python runtime. Wait for **Ready offline** on the home screen before disconnecting. Use the same browser profile and site address to resume. Browser storage can be cleared by private browsing, site-data settings or device storage pressure. A game URL alone cannot transfer the save to another device. Open one live table tab per game.

The React app uses a hash route for saved games. A dedicated Pyodide worker runs the existing Python engine with [Fast 20.11](../docs/V20_NEGOTIATION.md) and the [final-point draw check](../docs/V20_DECISIONS.md#one-point-from-winning) by default for new games. Existing saves retain their [bot mode](../docs/V20.md). The worker renders seat-filtered JSON for the UI and stores the full local game, including hidden cards, in IndexedDB. This is local practice, so device owners can inspect the underlying storage. There is no remote game service or player account. GitHub Pages serves the files. Feedback downloads a CSV only when requested.

## Following the game

The banner names the roller and shows the total and each player’s resource gains. Tap the dice to see past rolls with their original payouts. After the first roll the sidebar shows the eight latest rolls. Select **Build costs** to see recipes or **All turns** for the full dashboard. On a phone tap **Turn log** beside your hand. The totals include only resources paid out on rolls. The newest actions appear first. Expand replies for negotiations or open Trades for completed deals. Gold marks score gains and red marks losses. **All moves** includes setup and individual actions. Saved games rebuild their roll history locally.

## Rebuild

Run `./setup.sh` with the full repository and then `python3 browser/build.py`. The build copies the configured UI into `.local/web/ui`, applies browser-specific changes to that copy, and produces the static site in `.local/web/ui/dist`. It requires npm, curl and tar. The browser archive includes the Python engine, NetworkX and strategy modules. The build checks NumPy and NetworkX downloads against the pinned Pyodide package lock. Do not publish the rest of the working directory.

The static site uses [Catanatron](https://github.com/bcollazo/catanatron/tree/ecf931181b9a65bb4116a2153fb78c16f1438e00) with the modifications in [patches](../patches) and [ui](../ui). The Catanatron license is included in the generated site. Python runs through [Pyodide 0.29.3](https://github.com/pyodide/pyodide/tree/0.29.3). NetworkX is included with its license and NumPy with its wheel metadata. The browser target does not load the Flask server, local SQLite files, personal notes, training data or previous saves.

Before a release, verify TypeScript in the generated UI, play both opening placements, reload a bookmarked game offline and check the published page with a fresh browser profile. The browser table defaults to Slow (longer pauses for builds and trades, shorter pauses for routine replies) and remembers an explicit pace choice. Automatic opening placement waits at most 850 ms per move. Manual advances one decision at a time. The desktop package retains its original Slow default.

## Recovering from an incomplete update

Open [the alternate launch page](https://azoghby.github.io/optimizing_catan_bots/play.html) while online in the same browser. It shares the original saves. Avoid clearing site data. **Try again** asks for a fresh copy while preserving the game route.

On each Pages deployment, retain the previous hashed JS and CSS files under `assets/` alongside the new build. Old HTML can still request them. Keep these compatibility files outside the new offline manifest by adding them after the build. With a temporary deployment index already populated from dist, use `git ls-tree -r origin/gh-pages -- assets | git update-index --index-info` before writing the tree for a release with unchanged terrain assets.
