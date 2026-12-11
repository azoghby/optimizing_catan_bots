"""Replay late turns of losing frozen v_11 seats with a deeper deterministic search."""

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import os
from tempfile import TemporaryDirectory
import sys

from catanatron import Color, Game
from catanatron.models.enums import ActionType as T
from catanatron.state_functions import get_actual_victory_points, get_player_freqdeck
from versions import export_policy
from player import BotPlayer as Candidate

ACTIONS = (
    T.BUILD_CITY,
    T.BUILD_SETTLEMENT,
    T.PLAY_ROAD_BUILDING,
    T.BUILD_ROAD,
    T.MARITIME_TRADE,
    T.PLAY_YEAR_OF_PLENTY,
)


def finish(position, actor, budget=1600, max_depth=7):
    """Bounded DFS of legal public build/exchange steps. Never draw/roll/steal."""
    visited = {}
    nodes = 0

    def search(game, depth):
        nonlocal nodes
        if game.winning_color() == actor:
            return ()
        if not depth or nodes >= budget:
            return
        state = game.state
        board = state.board
        key = (
            tuple(get_player_freqdeck(state, actor)),
            tuple(state.resource_freqdeck),
            frozenset((n, k) for n, (c, k) in board.buildings.items() if c == actor),
            frozenset(edge for edge, c in board.roads.items() if c == actor),
            state.free_roads_available,
            frozenset(a.action_type for a in game.playable_actions),
        )
        if visited.get(key, -1) >= depth:
            return
        visited[key] = depth
        for kind in ACTIONS:
            for a in game.playable_actions:
                if nodes >= budget:
                    return
                if a.action_type == kind:
                    trial = game.copy()
                    nodes += 1
                    trial.execute(a)
                    tail = search(trial, depth - 1)
                    if tail is not None:
                        return (a,) + tail

    return search(position, max_depth), nodes


def candidate_finish(position, actor):
    """Replay the deployed chooser. Stop before any random or negotiated step."""
    game = position.copy()
    player = Candidate(actor)
    path = []
    for _ in range(16):
        move = player.decide(game, game.playable_actions)
        if move.action_type not in ACTIONS:
            return ()
        game.execute(move)
        path.append(move)
        if game.winning_color():
            return path if game.winning_color() == actor else ()
    return ()


def audit(seed):
    from baseline.player import BotPlayer

    game = Game([BotPlayer(c) for c in Color], seed=seed)
    snapshots = []

    def record(player, game, actions):
        action = player.decide(game, actions)
        if (
            get_actual_victory_points(game.state, player.color) >= 8
            and any(a.action_type == T.END_TURN for a in actions)
            and any(a.action_type in ACTIONS for a in actions)
        ):
            snapshots.append((player.color, game.copy(), action))
        return action

    winner = game.play(decide_fn=record)
    counts = Counter(games=1, finished=int(winner is not None))
    examples = []
    for actor, position, action in snapshots:
        if actor == winner:
            continue
        counts["positions"] += 1
        path, nodes = finish(position, actor)
        counts["searched"] += nodes
        if nodes >= 1600:
            counts["capped"] += 1
        if path:
            counts["winning_positions"] += 1
            recovered = candidate_finish(position, actor)
            counts["recovered"] += bool(recovered)
            index = len(position.state.action_records)
            examples.append(
                (
                    seed,
                    index,
                    actor.value,
                    str(action),
                    [(a.action_type.name, a.value) for a in path],
                    bool(recovered),
                )
            )
    counts["affected_boards"] = int(bool(examples))
    return counts, examples


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=int, default=280000)
    parser.add_argument("--seeds", type=int, default=240)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if os.environ.get("PYTHONHASHSEED") != "0":
        os.execve(
            sys.executable, [sys.executable, *sys.argv], {**os.environ, "PYTHONHASHSEED": "0"}
        )
    with TemporaryDirectory() as d:
        export_policy(d, "v_11", "baseline")
        sys.path.insert(0, d)
        with ProcessPoolExecutor(args.workers) as pool:
            total = Counter()
            for counts, examples in pool.map(audit, range(args.start, args.start + args.seeds)):
                total.update(counts)
                for ex in examples:
                    print(ex, flush=True)
            print(total)
