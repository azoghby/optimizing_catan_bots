"""Compare a pinned public-information robber experiment with the unmodified policy.

Use --finish for acting-seat win rates as well as survival until its next turn.
The historical patch uses v_11 continuations. With --race-only, all seats use
the reference release after the first move; each pair shares future rolls and
remaining deck order. Both modes preserve the recorded hands.
"""

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import partial
import os
from pathlib import Path
import random
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from catanatron import Color, Game
from catanatron.game import TURNS_LIMIT
from catanatron.models.enums import ActionRecord, ActionType as T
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


def outcome(game, move, seed, horizon, finish, paired_dice=False):
    from baseline.player import BotPlayer

    branch = game.copy()
    branch.random = branch.state.random = random.Random(seed)
    branch.state.players = [BotPlayer(c) for c in branch.state.colors]
    dice = random.Random(seed ^ 0x16A)
    if paired_dice:
        random.Random(seed ^ 0xCD7).shuffle(branch.state.development_listdeck)
    branch.execute(move)
    def advance():
        action = branch.state.current_player().decide(branch, branch.playable_actions)
        record = None
        if paired_dice and action.action_type == T.ROLL:
            record = ActionRecord(action, (dice.randint(1, 6), dice.randint(1, 6)))
        branch.execute(action, action_record=record)
    while not branch.winning_color() and branch.state.num_turns < horizon:
        advance()
    winner = branch.winning_color()
    alive = winner in (None, move.color)
    if finish:
        while not winner and branch.state.num_turns < TURNS_LIMIT:
            advance()
            winner = branch.winning_color()
        if winner is None:
            raise RuntimeError("unfinished paired continuation")
    return int(alive), int(winner == move.color)


def audit(seed, repetitions, finish, paired_dice=False):
    from baseline.player import BotPlayer
    from incumbent.player import BotPlayer as Incumbent
    from defender.player import BotPlayer as Shadow

    game = Game([BotPlayer(c) for c in Color], seed=seed)
    counts = Counter(boards=1)
    while not game.winning_color() and game.state.num_turns < TURNS_LIMIT:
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
                            outcome(game, move, seed * 100 + j, horizon, finish, paired_dice)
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
    parser.add_argument("--race-only", action="store_true",
                        help="use the reference for all seats and replace only its robber finish model")
    parser.add_argument("--risk-penalty", type=float,
                        help="override the frozen policy’s penalty on simulated robber finish risk")
    parser.add_argument("--ablate-penalty", action="store_true",
                        help="compare the new finish model at the reference and candidate penalties")
    args = parser.parse_args()
    if args.ablate_penalty and (not args.race_only or args.risk_penalty is None):
        parser.error("--ablate-penalty requires --race-only and --risk-penalty")
    if os.environ.get("PYTHONHASHSEED") != "0":
        os.execve(
            sys.executable, sys.orig_argv, {**os.environ, "PYTHONHASHSEED": "0"}
        )
    with TemporaryDirectory() as directory:
        export_policy(directory, args.reference if args.race_only else "v_11", "baseline")
        for package in ("incumbent", "defender"):
            export_policy(directory, args.reference, package)
        patch = Path(__file__).resolve().parents[1] / "experiments" / "expansion_defense.patch"
        if args.race_only:
            shutil.copyfile(Path(__file__).resolve().parents[1] / "bots/race_search.py", Path(directory, "defender", "race_search.py"))
        else:
            subprocess.run(["git", "apply", str(patch)], cwd=Path(directory, "defender"), check=True)
        if args.ablate_penalty:
            shutil.copyfile(Path(directory, "defender", "race_search.py"), Path(directory, "incumbent", "race_search.py"))
        if args.risk_penalty is not None:
            chooser = Path(directory, "defender", "bot.py")
            code = chooser.read_text()
            if "28 * risk" not in code:
                raise ValueError("reference risk coefficient changed")
            chooser.write_text(code.replace("28 * risk", f"{args.risk_penalty} * risk"))
        sys.path.insert(0, directory)
        if not args.race_only:
            check_expansion()
        run = partial(audit, repetitions=args.continuations, finish=args.finish, paired_dice=args.race_only)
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
