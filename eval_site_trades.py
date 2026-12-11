"""Play through off-turn trade replies that change due to a settlement race."""

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import os
import random
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from catanatron import Color, Game
from catanatron.models.enums import ActionType as T
from player import BotPlayer
from versions import export_policy


def replay(game, move, seed):
    from baseline.player import BotPlayer as Frozen

    branch = game.copy()
    branch.random = branch.state.random = random.Random(seed)
    branch.state.players = [Frozen(c) for c in branch.state.colors]
    board = branch.state.board
    sites = set(board.buildable_node_ids(move.color))
    for edge in board.buildable_edges(move.color):
        sites.update(board.board_buildable_ids.intersection(edge))
    proposer = branch.state.colors[branch.state.current_turn_index]
    rivals = set(board.buildable_node_ids(proposer))
    for edge in board.buildable_edges(proposer):
        rivals.update(board.board_buildable_ids.intersection(edge))
    contested = {n for n in sites if n in rivals or rivals.intersection(board.buildable_subgraph[n])}
    start = len(branch.state.action_records)
    branch.execute(move)
    winner = branch.play()
    if winner is None:
        raise RuntimeError(f"Unfinished trade continuation at {seed}")
    closed = cut_off = False
    for record in branch.state.action_records[start:]:
        action = record.action
        if action.action_type == T.END_TURN:
            break
        if action.action_type == T.CONFIRM_TRADE:
            closed = action.value[-1] == move.color
        if action.action_type == T.BUILD_SETTLEMENT:
            cut_off |= bool(sites.intersection({action.value, *board.buildable_subgraph[action.value]}))
    secured = False
    own_turns = 0
    for record in branch.state.action_records[start:]:
        action = record.action
        if action.color != move.color:
            continue
        if action.action_type == T.BUILD_SETTLEMENT and action.value in contested:
            secured = True
        if action.action_type == T.END_TURN:
            own_turns += 1
            if own_turns == 2:
                break
    return (winner == move.color, closed, cut_off, secured)


def examine(task):
    from baseline.player import BotPlayer as Frozen

    seed, repeats = task
    game = Game([Frozen(c) for c in Color], seed=seed)
    observers = {c: BotPlayer(c) for c in Color}
    counts = Counter(boards=1)
    while not game.winning_color() and game.state.num_turns < 1000:
        actions = game.playable_actions
        if any(a.action_type == T.REJECT_TRADE for a in actions):
            player = observers[game.state.current_color()]
            new = player.decide(game, actions)
            with patch("bot.contested_trade_cost", return_value=lambda gets, pays: 0.):
                old = player.decide(game, actions)
            counts["replies_screened"] += 1
            if old != new:
                counts["changed"] += 1
                for label, move in (("before", old), ("after", new)):
                    for i in range(repeats):
                        results = replay(game, move, 101 * seed + i)
                        for metric, value in zip(("own_wins", "closed_with_actor", "cutoff", "secured"), results):
                            counts[label, metric] += value
                return counts
        game.play_tick()
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=int, default=333000)
    parser.add_argument("--boards", type=int, default=180)
    parser.add_argument("--repeats", type=int, default=4)
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    if os.environ.get("PYTHONHASHSEED") != "0":
        os.execve(sys.executable, [sys.executable, *sys.argv], {**os.environ, "PYTHONHASHSEED": "0"})
    with TemporaryDirectory() as d:
        export_policy(d, "v_12", "baseline")
        sys.path.insert(0, d)
        with ProcessPoolExecutor(args.workers) as pool:
            rows = list(pool.map(examine, [(args.start + i, args.repeats) for i in range(args.boards)]))
    counts = sum(rows, Counter())
    print(counts)
    changes = [r for r in rows if r["changed"]]
    rng = random.Random(3517)
    for metric in ("own_wins", "cutoff", "secured"):
        differences = [r["after", metric] - r["before", metric] for r in changes]
        if differences:
            draws = sorted(100 * sum(rng.choices(differences, k=len(changes))) / (args.repeats * len(changes))
                           for _ in range(4000))
            print(metric, "difference in percentage points, board-bootstrap 95% interval",
                  round(draws[99], 2), round(draws[3899], 2))
