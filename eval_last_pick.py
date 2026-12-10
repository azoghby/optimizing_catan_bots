"""Compare both final opening settlements when v_8's cutoff rule changes the pick."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import os
import random
import sys
from unittest.mock import patch

from catanatron import Color, Game
from opening_plan import OpeningDraft
from player import BotPlayer


def last_pick(seed):
    game = Game([BotPlayer(color) for color in Color], seed=seed)
    for _ in range(14):
        game.play_tick()
    return game


def play_alternatives(seed):
    game = last_pick(seed)
    player = game.state.current_player()
    with_cutoff = player.decide(game, game.playable_actions)
    with patch.object(OpeningDraft, "expansion_denial", return_value=0):
        without_cutoff = player.decide(game, game.playable_actions)
    if without_cutoff == with_cutoff:
        return Counter()
    result = Counter(changed=1)
    for repetition in range(3):
        for label, placement in (("without", without_cutoff), ("with", with_cutoff)):
            # Game.copy shares the RNG and player objects. Recreate both to
            # keep the dice, deck and each player's memory independent.
            branch = last_pick(seed)
            branch.random = branch.state.random = random.Random(seed * 3 + repetition)
            branch.execute(placement)
            winner = branch.play()
            result["unfinished"] += winner is None
            result[label] += int(winner == player.color)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=int, default=215000)
    parser.add_argument("--seeds", type=int, default=400)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if os.environ.get("PYTHONHASHSEED") != "0":
        os.execve(sys.executable, [sys.executable, *sys.argv], {**os.environ, "PYTHONHASHSEED": "0"})
    with ProcessPoolExecutor(args.workers) as pool:
        counts = sum(pool.map(play_alternatives, range(args.start, args.start + args.seeds)), Counter())
    print(f"{counts['changed']}/{args.seeds} boards changed; {counts['changed'] * 3} paired games")
    print(f"Last seat wins with cutoff {counts['with']}, without {counts['without']}; "
          f"{counts['unfinished']} games unfinished")
