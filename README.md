# Catan Winter Project

Run `./setup.sh` once online with Git, uv, Node and npm installed. Then run `./play.sh` and open http://127.0.0.1:5071. Leave the terminal running while playing. The default table seats you as Red with three Winter bots, a base map, seven-card discard threshold and a ten-point target.

Click Start, then click a pulsing intersection and an adjoining pulsing road when your setup turn arrives. Use Offer trade after rolling to enter quantities for each resource you give and request. Each seat answers, then the proposer chooses a partner if anyone accepted. The separate Trade menu handles banks and ports. Games are saved to games.sqlite. Bookmark the game URL to resume after restarting.

Tune the scores in bot.py, then restart the server. winter.py passes the acting seat's hand, the public board, its choices and whether it has offered this turn. No shared bot memory or network calls. Catanatron supplies rules, map generation, storage, and the React board under GPL-3.0-or-later. setup.sh pins its commit. catanatron.patch integrates the trade controls, default seats and rules, and corrects trade validation and responder order.

Bot pace is saved in this browser. Slow waits three seconds before each bot action. Manual waits for Next bot move. The latest move appears beside the pace control, and a ring or outline marks the latest settlement, city, or road until the next action.
