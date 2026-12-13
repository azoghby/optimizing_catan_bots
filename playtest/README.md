# Offline player pilot

Start with 6–10 volunteers across experience levels on machines with the prototype already installed. This is a suggested usability pilot. Track invitation and response counts separately. Read the [study plan](../docs/BENCHMARK_REVIEW.md) before recruiting.

## Invitation draft

> Would you try one offline practice game and tell me about one decision that made sense and one that puzzled you? I'm testing whether the opponents feel believable. This independent project is separate from Colonist. Participation is optional and you can stop at any point. Even a failed launch is useful feedback. I'll review your responses privately and report only group results. Please leave out personal details and game files.

Give volunteers the [participant guide](../docs/OFFLINE_PLAYTEST.md). Copy [template.csv](template.csv) to responses.csv in this directory and enter returned records in attempt order. Use random codes with letters, digits, underscores or dashes. Keep files private. Only the blank CSV template is intended for Git. Treat free text as untrusted and import it as plain text if using a spreadsheet.

From this directory run the following with Python 3. No network or packages are needed.

```sh
python3 summarize.py responses.csv
python3 summarize.py --first responses.csv
python3 summarize.py --include-partial responses.csv
python3 -m unittest -v
```

The first report uses completed games for ratings and known results for win rates. Ratings combine all assistance levels. Win rates are separate for unassisted, assisted and unknown sessions. Each tester has equal weight within each version and win-rate group. A tester may contribute to several groups. The second uses first attempts only. The third includes ratings from unfinished sessions. All reports count failed attempts. Offline status is self-reported. Review experience bands and written examples privately. Keep setup problems separate from judgments of opponent quality.

Each record needs a tester code, an attempt code, a version such as `v_17`, and yes/no answers for offline and completed. Codes start with a letter or digit and can contain up to 48 characters. Leave unknown outcomes blank. The final column after `notes` is `assisted`. Use `yes` if a bot made at least one move for Red, `no` if the player confirms no bot moves for Red (switching control alone does not count), and `unknown` or a blank cell otherwise. Only explicit `no` responses enter the unassisted win rate. Older files with the original header are accepted as assistance unknown. To combine old and new files, pass them separately, for example `python3 summarize.py old.csv responses.csv`. Use the experience bands and issue categories in the guide. If required details are missing, keep the response separately and record the exclusion instead of guessing. The CLI rejects duplicates even across files. It reads files in command-line order and rows from top to bottom. The first attempt for a tester and version can be a failed launch. Combine both flags to include ratings from those attempts.

Validation errors identify the input by file number where available. The report omits filenames, codes and notes. Review small groups privately because a summary with one tester can still reveal their responses. Do not paste individual responses into a public issue.

## Build the volunteer package

From a full checkout, run `python3 playtest/package.py`. The resulting `.local/playtest/Offline-practice.zip` includes the project source, pinned setup patches, exported historical opponents, a launcher and feedback materials. It excludes local saves, notes, training data, the Git repository and installed dependencies. Check the ZIP contents before sharing. Send only the original ZIP. An extracted folder may contain a volunteer's private game database.

The pilot preselects one Human and three v_17 seats. It uses port 5072 so it can coexist with a development server on 5071. The first run requires an internet connection, Git, uv, Node 24 and npm 11. Subsequent starts reuse the installed files. Testers can open Start.command on macOS or run `sh Start.command` in a terminal from the extracted directory. The launcher is unsigned. Only macOS on Apple Silicon has been exercised.


## Mac launcher

Run `python3 playtest/easy_package.py` to create `.local/playtest/Offline-practice-Mac.zip`. The Mac launcher uses the built-in shell, curl, tar, patch and shasum. It verifies the runtime and engine downloads against embedded SHA-256 digests, installs dependencies locally and removes temporary build files. Players do not need to install the developer tools listed above separately. The launcher is unsigned. Changes to the runtime versions or engine pin require new verified hashes. Both archives contain the local feedback form.
