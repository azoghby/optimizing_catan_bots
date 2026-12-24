# Catan practice bots

## [Play now in your browser →](https://azoghby.github.io/optimizing_catan_bots/practice.html)

Play as Red against three bots. First to 10 points wins. **No install or account needed.**

[Player guide](docs/OFFLINE_PLAYTEST.md) · [Give feedback](https://azoghby.github.io/optimizing_catan_bots/feedback.html) · [Developer guide](docs/DEVELOPMENT.md)

Choose **Normal** for quick turns or **Expert** for deeper simulations of close decisions. Both use the same trade model, trained on 92,148 simulated counteroffers. [How the bots think](docs/V20.md)

### Your first game

1. Select **Play now** or **New game**. Choose an outlined corner for your settlement, then a dashed edge for your road.
2. Open **Turn log** beside your cards to see who collected resources. Review builds and steals, or open **Trades** to see both sides of each deal.
3. Use **How to play** for the rules. On a phone, open **Table** for build costs and bot speed.

**Playing offline** — Visit once online and wait for **Ready offline**. Bookmark the play link and use **Resume game** in the same browser. Saves stay on that device and disappear if you clear site data. Share the play link above with friends.

**After a game** — Choose **Give feedback** to download a CSV you can share privately. Nothing is sent automatically.

<details>
<summary>Optional desktop downloads</summary>

**[Download offline practice for Mac](https://github.com/azoghby/optimizing_catan_bots/releases/download/offline-pilot-1/Offline-practice-Mac.zip)** · [Linux and developer ZIP](https://github.com/azoghby/optimizing_catan_bots/releases/download/offline-pilot-1/Offline-practice.zip) · [Release notes](https://github.com/azoghby/optimizing_catan_bots/releases/tag/offline-pilot-1)

1. **Unzip and open `Start.command`** on your Mac while online. The first run installs dependencies in the folder. Allow 1.5 GB of free space. No separate Python or Node installation is needed for the Mac ZIP.
2. **Click Start** when the browser opens. You’re already seated against three v_17 opponents. Keep the terminal open.
3. **Play offline** by reopening `Start.command` from the same folder after setup. Keep your game URL to resume later. Open `feedback.html` to save feedback privately.

Tested on Apple silicon. The Mac launcher is unsigned. Intel and Linux are unverified. For Linux, install Git, uv, Node 24 and npm 11, then run `sh Start.command` from the extracted developer ZIP. [Player guide](docs/OFFLINE_PLAYTEST.md)

</details>

### Explore the project

| Start here | What you’ll find |
| --- | --- |
| [Auction V2 results](docs/AUCTION_V2.md) | Compare the OpenHex challenger against Auction on 2,560 unseen boards |
| [OpenHex benchmarks](docs/OPENHEX.md) | Test the bots locally or enter the four-player ladder |
| [Bot strategy](bots/) | How the bots choose settlements, negotiate trades and plan turns |
| [Browser game](browser/README.md) | Offline play, local saves and build instructions |
| [Development and research](docs/DEVELOPMENT.md) | Run a local table, replay a decision or compare strategies |
| [Playtesting](playtest/README.md) | Volunteer materials and feedback tools |

Built on [Catanatron](https://github.com/bcollazo/catanatron). [Trade negotiation results](docs/V20_NEGOTIATION.md) · [Development history](docs/development-history.md)
