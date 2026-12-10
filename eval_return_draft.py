"""Predict the next settlement before observing intervening picks in frozen v_8 drafts."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import os
import sys
from tempfile import TemporaryDirectory

from catanatron import Color, Game
from opening_plan import OpeningDraft
from trade_policy import PublicSeat
from versions import export_policy


def frozen_predictions(draft, node):
    seat = draft.snake.index(draft.color)
    score = draft.economy.pair[node] + .85 * draft.economy.early_build_readiness(node, seat, 4)
    choices = []
    for style in range(len(draft.economy.styles)):
        remaining = draft.replies(len(draft.board.buildings) + 1,
                                  draft.available - draft.excludes[node],
                                  {**draft.first, draft.color: node}, style)
        choices.append(max(remaining, key=lambda n: (score[n], -n)))
    return choices


def audit(seed):
    from baseline.player import BotPlayer
    from baseline.opening_plan import OpeningDraft as Previous
    game = Game([BotPlayer(c) for c in Color], seed=seed)
    seats = tuple(PublicSeat(c, 0, 0) for c in game.state.colors)
    predictions = {}
    result = Counter()
    for step in range(8):
        player = game.state.current_player()
        board = game.state.board
        action = player.decide(game, game.playable_actions)
        if step < 4:
            old = frozen_predictions(Previous(board, player.color, seats), action.value)
            options = OpeningDraft(board, player.color, seats).return_options(action.value)
            predictions[player.color] = old, [n for n, _ in options]
        elif step > 4:  # Fourth seat takes both picks without any rival reply.
            for label, choices in zip(("v8", "v9"), predictions[player.color]):
                counts = Counter(choices)
                top = min(counts, key=lambda n: (-counts[n], n))
                result[label, "exact"] += top == action.value
                result[label, "available"] += top in board.board_buildable_ids
                result[label, "share"] += counts[action.value] / len(choices)
        game.execute(action)
        game.play_tick()  # starting road
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=int, default=225000)
    parser.add_argument("--seeds", type=int, default=200)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if os.environ.get("PYTHONHASHSEED") != "0":
        os.execve(sys.executable, [sys.executable, *sys.argv], {**os.environ, "PYTHONHASHSEED": "0"})
    with TemporaryDirectory() as directory:
        export_policy(directory, "v_8", "baseline")
        sys.path.insert(0, directory)
        with ProcessPoolExecutor(args.workers) as pool:
            totals = sum(pool.map(audit, range(args.start, args.start + args.seeds)), Counter())
    print(3 * args.seeds, "return picks;", totals)
