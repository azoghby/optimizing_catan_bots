"""Compare a pinned public-information robber experiment with the unmodified policy.

Use --finish for acting-seat win rates as well as survival until its next turn.
Outcomes use v_11 for every continuation seat and preserve the recorded private
hands. These branches vary future chance, not the pre-decision hidden world.
"""

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import partial
import os
from pathlib import Path
import random
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from catanatron import Color, Game
from catanatron.models.enums import ActionType as T
from catanatron.state_functions import get_visible_victory_points
from versions import export_policy


def check_expansion():
    """A fully funded road and settlement at nine points can be stopped by a steal."""
    from catanatron.models.enums import Action
    from catanatron.models.player import SimplePlayer
    from defender.intelligence import BuildForecast
    from defender.race_search import finish_risk, scoring_routes
    from defender.trade_policy import PublicSeat, TradeTable

    board = Game([SimplePlayer(c) for c in Color], seed=2).state.board
    actor, rival, other, last = Color
    board.build_settlement(rival, 24, True)
    board.build_road(rival, sorted(board.buildable_edges(rival))[0])
    cards = (2, 2, 1, 1, 0)
    forecast = BuildForecast((), (0.1,) * 5, (4,) * 5, cards)
    seat = PublicSeat(rival, 9, 6, holdings=cards, forecast=forecast, hand_worlds=(cards,))
    assert not board.buildable_node_ids(rival) and (cards, 1) in scoring_routes(board, seat)
    table = TradeTable(
        (PublicSeat(actor, 5, 1), seat, PublicSeat(other, 5, 1), PublicSeat(last, 5, 1)), actor
    )
    block = next(k for k, t in board.map.land_tiles.items() if 24 in t.nodes.values())
    steal = Action(actor, T.MOVE_ROBBER, (block, rival))
    miss = Action(actor, T.MOVE_ROBBER, ((0, 0, 0), other))
    risk = finish_risk(board, actor, table, (steal, miss))
    assert risk[miss] == 1 and risk[steal] < 0.25


def outcome(game, move, seed, horizon, finish):
    from baseline.player import BotPlayer

    branch = game.copy()
    branch.random = branch.state.random = random.Random(seed)
    branch.state.players = [BotPlayer(c) for c in branch.state.colors]
    branch.execute(move)
    while not branch.winning_color() and branch.state.num_turns < horizon:
        branch.play_tick()
    winner = branch.winning_color()
    alive = winner in (None, move.color)
    if finish and not winner:
        winner = branch.play()
    return int(alive), int(winner == move.color)


def audit(seed, repetitions, finish):
    from baseline.player import BotPlayer
    from incumbent.player import BotPlayer as Incumbent
    from defender.player import BotPlayer as Shadow

    game = Game([BotPlayer(c) for c in Color], seed=seed)
    counts = Counter(boards=1)
    while not game.winning_color() and game.state.num_turns < 1000:
        actions = game.playable_actions
        if actions[0].action_type == T.MOVE_ROBBER:
            actor = game.state.current_color()
            if max(get_visible_victory_points(game.state, c) for c in Color if c != actor) >= 7:
                old = Incumbent(actor).decide(game, actions)
                new = Shadow(actor).decide(game, actions)
                counts["eligible"] += 1
                if old != new:
                    counts["changed_boards"] += 1
                    horizon = game.state.num_turns + len(game.state.colors)
                    results = []
                    for move in (old, new):
                        samples = (
                            outcome(game, move, seed * 100 + j, horizon, finish)
                            for j in range(repetitions)
                        )
                        results.append(tuple(map(sum, zip(*samples))))
                    (old_alive, old_wins), (new_alive, new_wins) = results
                    counts.update(old_survived=old_alive, new_survived=new_alive)
                    if finish:
                        counts.update(old_wins=old_wins, new_wins=new_wins)
                    return counts, (
                        seed,
                        len(game.state.action_records),
                        old_alive,
                        new_alive,
                        old_wins,
                        new_wins,
                    )
        game.play_tick()
    return counts, None


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", default="v_12")
    parser.add_argument("--start", type=int, default=288000)
    parser.add_argument("--boards", type=int, default=160)
    parser.add_argument("--workers", type=int, default=5)
    parser.add_argument("--continuations", type=int, default=12, choices=range(1, 101), metavar="N")
    parser.add_argument("--finish", action="store_true")
    args = parser.parse_args()
    if os.environ.get("PYTHONHASHSEED") != "0":
        os.execve(
            sys.executable, [sys.executable, *sys.argv], {**os.environ, "PYTHONHASHSEED": "0"}
        )
    with TemporaryDirectory() as directory:
        export_policy(directory, "v_11", "baseline")
        for package in ("incumbent", "defender"):
            export_policy(directory, args.reference, package)
        patch = Path(__file__).resolve().parent / "experiments" / "expansion_defense.patch"
        subprocess.run(["git", "apply", str(patch)], cwd=Path(directory, "defender"), check=True)
        sys.path.insert(0, directory)
        check_expansion()
        run = partial(audit, repetitions=args.continuations, finish=args.finish)
        with ProcessPoolExecutor(args.workers) as pool:
            total = Counter()
            examples = []
            for counts, sample in pool.map(run, range(args.start, args.start + args.boards)):
                total.update(counts)
                if sample:
                    print(sample, flush=True)
                    examples.append(sample)
            print(total)
            for i, label in [(2, "survival"), (4, "acting-seat victory")]:
                if examples and (i == 2 or args.finish):
                    delta = np.array([r[i + 1] - r[i] for r in examples]) / args.continuations
                    sample = np.random.default_rng(456).choice(delta, (20000, len(delta)))
                    print(
                        label,
                        "change among disagreements",
                        delta.mean(),
                        "paired board bootstrap 95%",
                        np.quantile(sample.mean(axis=1), [0.025, 0.975]),
                    )
