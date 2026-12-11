"""Replay final robber decisions of losing v_11 seats; evaluate alternative blocks."""

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import os
import random
import sys
from tempfile import TemporaryDirectory

from catanatron import Color, Game
from catanatron.models.enums import ActionType as T
from versions import export_policy


def survives(position, move, seed, horizon):
    from baseline.player import BotPlayer

    branch = position.copy()
    branch.random = branch.state.random = random.Random(seed)
    branch.state.players = [BotPlayer(c) for c in branch.state.colors]
    branch.execute(move)
    while not branch.winning_color() and branch.state.num_turns < horizon:
        branch.play_tick()
    return branch.winning_color() in (None, move.color)


def replay_decision(board_seed, index, chance_start, repetitions):
    """Compare every legal robber decision at one recorded point in a frozen game."""
    from baseline.player import BotPlayer

    game = Game([BotPlayer(c) for c in Color], seed=board_seed)
    for _ in range(index):
        if game.winning_color():
            raise ValueError("decision index exceeds the game length")
        game.play_tick()
    if not all(action.action_type == T.MOVE_ROBBER for action in game.playable_actions):
        raise ValueError("the selected decision is not a robber placement")
    incumbent = game.state.current_player().decide(game, game.playable_actions)
    horizon = game.state.num_turns + len(game.state.colors)
    for action in game.playable_actions:
        successes = sum(
            survives(game, action, chance_start + n, horizon) for n in range(repetitions)
        )
        print(
            action.value,
            "survived",
            successes,
            "/",
            repetitions,
            "baseline choice" if action == incumbent else "",
            flush=True,
        )


def audit(seed):
    from baseline.player import BotPlayer

    game = Game([BotPlayer(c) for c in Color], seed=seed)
    latest = {}

    def record(player, state, actions):
        choice = player.decide(state, actions)
        if choice.action_type == T.MOVE_ROBBER:
            latest[player.color] = state.copy(), choice
        return choice

    winner = game.play(decide_fn=record)
    result = Counter(boards=1)
    samples = []
    for color, (position, move) in latest.items():
        horizon = position.state.num_turns + len(position.state.colors)
        if not winner or color == winner or game.state.num_turns >= horizon:
            continue
        result["positions"] += 1

        # Find a promising alternative retrospectively, then evaluate it on
        # distinct continuations. The first two samples cannot enter the score.
        def outcomes(candidate, seeds):
            return sum(
                survives(position, candidate, seed * 101 + offset, horizon) for offset in seeds
            )

        original = outcomes(move, range(2))
        alternative = move
        best = original
        for candidate in position.playable_actions:
            if best == 2:
                break
            if candidate != move:
                score = outcomes(candidate, range(2))
                if score > best:
                    alternative, best = candidate, score
        if alternative == move:
            continue
        result["changed"] += 1
        held = range(2, 10)
        old = outcomes(move, held)
        new = outcomes(alternative, held)
        result["original_survived"] += old
        result["alternative_survived"] += new
        samples.append(
            (seed, len(position.state.action_records), move.value, alternative.value, old, new)
        )
    return result, samples


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=int, default=282000)
    parser.add_argument("--seeds", type=int, default=120)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument(
        "--decision", type=int, help="replay all blocks at this action index on --start"
    )
    parser.add_argument("--chance-start", type=int, default=998001)
    parser.add_argument("--continuations", type=int, default=128)
    args = parser.parse_args()
    if os.environ.get("PYTHONHASHSEED") != "0":
        os.execve(
            sys.executable, [sys.executable, *sys.argv], {**os.environ, "PYTHONHASHSEED": "0"}
        )
    with TemporaryDirectory() as directory:
        export_policy(directory, "v_11", "baseline")
        sys.path.insert(0, directory)
        if args.decision is not None:
            replay_decision(args.start, args.decision, args.chance_start, args.continuations)
            sys.exit(0)
        with ProcessPoolExecutor(args.workers) as pool:
            total = Counter()
            for counts, examples in pool.map(audit, range(args.start, args.start + args.seeds)):
                total.update(counts)
                for item in examples:
                    print(item, flush=True)
            print(total)
