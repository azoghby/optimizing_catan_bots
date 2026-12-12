"""Find the first changed development purchase or boxed/late award decision on v_15 games."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import partial
import os
import random
import sys
from tempfile import TemporaryDirectory

from catanatron import Color, Game
from catanatron.game import TURNS_LIMIT
from catanatron.models.enums import ActionRecord, ActionType as T
from catanatron.state_functions import get_actual_victory_points
from versions import export_policy


def play_branch(position, move, seed):
    from reference.player import BotPlayer

    game = position.copy()
    game.state.players = [BotPlayer(c) for c in game.state.colors]
    game.random = game.state.random = random.Random(seed)
    dice = random.Random(seed ^ 0x932)
    random.Random(seed ^ 0x840).shuffle(game.state.development_listdeck)
    turns = 0
    early_build = False
    hero = move.color
    while game.state.num_turns < TURNS_LIMIT:
        record = None
        if move.action_type == T.ROLL:
            record = ActionRecord(move, (dice.randint(1, 6), dice.randint(1, 6)))
        game.execute(move, action_record=record)
        if move.color == hero:
            turns += move.action_type == T.END_TURN
            early_build |= turns <= 2 and move.action_type in (T.BUILD_CITY, T.BUILD_SETTLEMENT)
        winner = game.winning_color()
        if winner:
            return int(winner == hero), int(early_build)
        move = game.state.current_player().decide(game, game.playable_actions)
    raise RuntimeError("unfinished continuation")


def audit(seed, repeats):
    from reference.player import BotPlayer
    from candidate.player import BotPlayer as New

    game = Game([BotPlayer(c) for c in Color], seed=seed)
    players = {c: New(c) for c in Color}
    counts = Counter()
    while not game.winning_color() and game.state.num_turns < TURNS_LIMIT:
        actor = game.state.current_player()
        moves = game.playable_actions
        old = actor.decide(game, moves)
        if (old.action_type == T.BUY_DEVELOPMENT_CARD or
                (get_actual_victory_points(game.state, actor.color) >= 7 and
                 any(a.action_type == T.END_TURN for a in moves))):
            new = players[actor.color].decide(game, moves)
            if new != old:
                group = "development" if old.action_type == T.BUY_DEVELOPMENT_CARD else "late"
                counts[group, "positions"] += 1
                for j in range(repeats):
                    for label, move in (("old", old), ("new", new)):
                        win, build = play_branch(game, move, seed * 19 + j)
                        counts[group, label, "wins"] += win
                        counts[group, label, "builds"] += build
                break
        game.execute(old)
    return counts


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--candidate", required=True)
    p.add_argument("--reference", default="v_15")
    p.add_argument("--start", type=int, default=591000)
    p.add_argument("--boards", type=int, default=120)
    p.add_argument("--repeats", type=int, default=4)
    p.add_argument("--workers", type=int, default=4)
    args = p.parse_args()
    if min(args.boards, args.repeats, args.workers) <= 0:
        p.error("counts must be positive")
    if os.environ.get("PYTHONHASHSEED") != "0":
        os.execve(sys.executable, [sys.executable, *sys.argv], {**os.environ, "PYTHONHASHSEED": "0"})
    with TemporaryDirectory() as directory:
        export_policy(directory, args.reference, "reference")
        export_policy(directory, args.candidate, "candidate")
        sys.path.insert(0, directory)
        with ProcessPoolExecutor(args.workers) as pool:
            counts = sum(pool.map(partial(audit, repeats=args.repeats),
                                  range(args.start, args.start+args.boards)), Counter())
    for group in ("development", "late"):
        print(group, "positions", counts[group, "positions"])
        for label in ("old", "new"):
            print(label, "wins", counts[group, label, "wins"], "early point builds", counts[group, label, "builds"])
