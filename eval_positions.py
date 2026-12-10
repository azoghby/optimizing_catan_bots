"""Measure opening-order effects in four-seat self-play on independent base boards."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from math import sqrt
import os
import sys
from tempfile import TemporaryDirectory

import numpy as np
from catanatron import Color, Game
from catanatron.models.enums import ActionType as T
from catanatron.state_functions import get_player_freqdeck
from eval_strategy import export_baseline


REVISION = "7204a012b560ee6be7650c8ff2ec9b5f4448d7db"


def play_board(seed):
    from baseline.player import BotPlayer
    game = Game([BotPlayer(color) for color in Color], seed=seed)
    picks = []
    while game.state.is_initial_build_phase:
        action = game.play_tick().action
        if action.action_type == T.BUILD_SETTLEMENT:
            picks.append((action.color, action.value))
    order = tuple(c for c, _ in picks[:4])
    assert tuple(c for c, _ in picks[4:]) == order[::-1]
    state = game.state
    result = Counter()
    total_pips = {}
    for seat, color in enumerate(order, start=1):
        nodes = [node for c, node in picks if c == color]
        resources = set()
        pips = []
        for node in nodes:
            tiles = [t for t in state.board.map.adjacent_tiles[node] if t.resource]
            pips.append(sum(6 - abs(7 - t.number) for t in tiles))
            resources.update(t.resource for t in tiles)
        total_pips[color] = sum(pips)
        result[seat, "first_pips"], result[seat, "second_pips"] = pips
        result[seat, "resources"] = len(resources)
        result[seat, "payout"] = sum(get_player_freqdeck(state, color))

    winner = game.play()
    if winner is None:
        result["unfinished"] = 1
    else:
        result[order.index(winner) + 1, "wins"] = 1
        # Split ties instead of giving a board with several leaders more weight.
        leaders = [c for c in order if total_pips[c] == max(total_pips.values())]
        result["top_pip_win"] = int(winner in leaders) / len(leaders)
    return result


def wilson(wins, games):
    z = 1.96
    p = wins / games
    center = (p + z*z / (2*games)) / (1 + z*z/games)
    margin = z * sqrt(p*(1-p)/games + z*z/(4*games*games)) / (1 + z*z/games)
    return center-margin, center+margin


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", default=REVISION)
    parser.add_argument("--start", type=int, default=150000)
    parser.add_argument("--seeds", type=int, default=1200)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if args.seeds < 1 or args.workers < 1:
        parser.error("seeds and workers must be positive")
    sums = Counter()
    with TemporaryDirectory() as tmp:
        export_baseline(tmp, args.revision)
        sys.path.insert(0, tmp)
        with ProcessPoolExecutor(args.workers) as workers:
            for board in workers.map(play_board, range(args.start, args.start + args.seeds), chunksize=2):
                sums.update(board)
        sys.path.remove(tmp)
    completed = args.seeds - sums["unfinished"]
    print(f"Revision {args.revision}, seeds {args.start}–{args.start + args.seeds - 1}; {completed}/{args.seeds} finished")
    if not completed:
        return
    counts = [sums[s, "wins"] for s in range(1,5)]
    print("seat | wins | win share (95% Wilson CI) | first pips | second pips | starting cards | resource types")
    for seat, wins in enumerate(counts, 1):
        lo, hi = wilson(wins, completed)
        metrics = [sums[seat, name]/args.seeds for name in ("first_pips", "second_pips", "payout", "resources")]
        print(f"{seat} | {wins} | {wins/completed:.2%} ({lo:.2%}–{hi:.2%}) | " + " | ".join(f"{x:.2f}" for x in metrics))
    # One pre-specified global test. Simulate the largest seat spread under
    # equal win chances, accounting for looking at all four seats.
    samples = np.random.default_rng(608).multinomial(completed, [.25]*4, size=100000)
    tail = np.count_nonzero(np.ptp(samples, axis=1) >= max(counts)-min(counts))
    print(f"Equal-seat test, max-minus-min spread: Monte Carlo p={(1+tail)/100001:.5f}")
    print(f"Uniform choice among top opening pip totals: {sums['top_pip_win']/completed:.2%} wins")


if __name__ == "__main__":
    if os.environ.get("PYTHONHASHSEED") != "0":
        os.execve(sys.executable, [sys.executable, *sys.argv], {**os.environ, "PYTHONHASHSEED": "0"})
    main()
