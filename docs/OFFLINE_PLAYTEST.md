# Try one offline game

Can you tell what the other players are trying to do? Would you come back for another game without an internet connection? We're looking for candid feedback on a local practice prototype. This is an independent test, separate from Colonist.

Taking part is voluntary. Stop whenever you like, skip any question, or keep your notes to yourself. A failed start or an unfinished game is useful feedback too.

## Play in a browser

1. Open [the practice table](https://azoghby.github.io/optimizing_catan_bots/practice.html) online. No account or install is needed. If testing offline, wait until **Ready offline** appears, disconnect if convenient and reopen the same link in the same browser.
2. Choose **Bots for new games** (Normal is preselected, Expert simulates close moves), then click **Play now** or **New game**. **Resume game** continues your saved table. Older Classic and Fast tables use Normal, and Advanced tables use Expert. You’re Red. When prompted, choose an outlined corner for a settlement, then a dashed edge for a road. **How to play** explains the rest.
3. On a phone, tap **Table** for building costs and bot settings. Open **Turn log** for moves and trades. Tap a development card in your hand to inspect or play it. Bots start on **Slow**, pausing longer for builds than for routine replies. Choose **Normal** for faster play or **Manual** to advance one bot action at a time. Return to **Home** to resume the latest game. Saves stay in this browser. Clearing site data can erase them.
4. Choose **Give feedback** at the table to include the outcome. If the game fails to load, use the [standalone form](https://azoghby.github.io/optimizing_catan_bots/feedback.html). The form downloads a CSV only when requested.

## If you chose the optional desktop ZIP

Use a machine where the prototype is already set up. First-time setup needs internet access. If setup was the obstacle, skip straight to the form. You don't need a Colonist account.

1. If convenient, disconnect from the internet **before launching** the local app. Skip this if it would interrupt anything else. Record whether you actually disconnected.
2. Run Start.command and open [the pilot table](http://127.0.0.1:5072). For a development checkout use [the regular table](http://127.0.0.1:5071). Choose **Base**, one **Human** and three **v_17** opponents. The pilot ZIP preselects v_17. In a development checkout, change the three v_9 seats.
3. Play as you normally would. **Slow** gives you time to watch. **Manual** lets you advance one bot move at a time.

## Capture two moments

Use **Bookmark this move** when an opponent makes a particularly good or puzzling decision. Look under **Saved moves** for the move number. If you can, capture one of each. Write down your impression before you see how the decision turns out.

For example, “Move 82, Blue. I thought Blue was saving for a city. After my trade refusal, Blue switched to a different plan. I would have made a counteroffer because I still wanted the deal.”

Use only information you could see at the time. If you couldn't tell what an opponent was doing, say so. There's no need to guess. Finish the game if you can, then restore your connection if you disconnected.

## Save feedback offline

Open **feedback.html** from the extracted folder in a browser. It works offline and saves a CSV only when you choose to download it. Keep your tester code if you play again. Review the file, then send just the feedback privately to the person who invited you. No results are submitted automatically.

## Plain text or manual CSV

Report your first attempt even if setup failed. A second attempt is optional. Use a separate row for each attempt. You can also reply in plain text using these field names.

```csv
tester_id,game_id,version,experience,offline,completed,human_win,credibility,negotiation,adaptation,issue_move,issue_type,notes
```

- **tester_id** — Use an anonymous code from your invitation or make up a random one. Reuse it for both attempts.
- **game_id** — Add an attempt number to your code, such as P72-1. Keep the actual game URL private.
- **version** — Enter v_17 for the planned test, including failed starts. If you played another version, report what you used.
- **experience** — Estimate how many games you played before today. Choose 0-5, 6-30, 31-100 or 101+.
- **offline** — Enter yes if disconnected throughout the attempt, otherwise no. Mention any reconnection in your notes.
- **completed** — Enter yes if you finished, otherwise no, including setup or launch failures.
- **human_win** — Enter yes if you won or no if a bot won. Leave blank for unfinished attempts.
- **credibility**, **negotiation**, **adaptation** — Rate how believable the opponents' decisions felt, how reasonable their trade responses seemed and how well they adjusted when blocked. For each, use 1 (very poor) to 5 (excellent). Leave blank if you couldn't judge.
- **issue_move** — Enter the move number of the main problem, if known.
- **issue_type** — Choose setup, launch, connection, strategy, trade, adaptation, interface or other. Leave blank if nothing went wrong.
- **notes** — Describe your bookmarked moments or where you got stuck. Would you play offline again? What one change would help most? If using CSV, wrap notes containing commas in double quotes.

**Share only what you choose.** Bookmarks and saves stay on the machine. A move number helps you find the decision locally, so include a short description for the reviewer. If you want your feedback included, send the completed text privately to the person who invited you. Omit names, account details, local URLs, screenshots, logs and save files. On a shared computer, others with access to the files may be able to read your notes.

## Optional check after the first game

If you have time, try the following in a second game. Pick **Manual**, choose **Let bot play** (**Let v_17 play** on desktop ZIP), then **Next bot move** once. Reload the same local game and choose **Take back seat** (**Take back** on desktop ZIP). Check that the move happened once, your seat was preserved and your private cards are visible only in your own view. If the next player is an opponent, continue with **Next bot move** until it is your turn. Describe anything unexpected in the second attempt's notes. Please mention whether watching the bot play your seat changed your impression.
