"""Compare the first changed late trade response per board against frozen opponents."""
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
from catanatron.models.enums import ActionType as T
from catanatron.state_functions import get_visible_victory_points
from versions import export_policy


def continuation(position, response, seed):
    from frozen.player import BotPlayer
    branch = position.copy()
    branch.random = branch.state.random = random.Random(seed)
    branch.state.players = [BotPlayer(c) for c in branch.state.colors]
    proposer = branch.state.colors[branch.state.current_turn_index]
    turn = branch.state.num_turns
    branch.execute(response)
    while branch.state.num_turns == turn and not branch.winning_color():
        branch.play_tick()
    immediate = branch.winning_color() == proposer
    winner = branch.winning_color() or branch.play()
    if winner is None:
        raise RuntimeError("continuation did not finish")
    return int(immediate), int(winner == response.color)


def compare(seed, repetitions):
    from candidate.player import BotPlayer as Candidate
    from frozen.player import BotPlayer as Previous
    game = Game([Previous(c) for c in Color], seed=seed)
    candidate = {c: Candidate(c) for c in Color}
    result = Counter()
    while not game.winning_color() and game.state.num_turns < TURNS_LIMIT:
        actor = game.state.current_player()
        legal = game.playable_actions
        old = actor.decide(game, legal)
        proposer = game.state.colors[game.state.current_turn_index]
        if (get_visible_victory_points(game.state, proposer) >= 7
                and any(a.action_type == T.REJECT_TRADE for a in legal)):
            result["decisions"] += 1
            new = candidate[actor.color].decide(game, legal)
            if old != new:
                result.update(changed_boards=1)
                change = old.action_type.name + " -> " + new.action_type.name
                result[change, "positions"] += 1
                for name, action in (("old", old), ("new", new)):
                    for j in range(repetitions):
                        immediate, defender = continuation(game, action, seed * 101 + j)
                        result[name, "gave_win"] += immediate
                        result[name, "defender_wins"] += defender
                        result[change, name, "immediate_proposer_wins"] += immediate
                        result[change, name, "defender_wins"] += defender
                return result
        game.execute(old)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", default="v_15")
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--start", type=int, default=558000)
    parser.add_argument("--boards", type=int, default=240)
    parser.add_argument("--repetitions", type=int, default=8)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if min(args.boards, args.repetitions, args.workers) < 1:
        parser.error("use positive counts")
    if os.environ.get("PYTHONHASHSEED") != "0":
        os.execve(sys.executable, [sys.executable, *sys.argv], {**os.environ, "PYTHONHASHSEED": "0"})
    with TemporaryDirectory() as tmp:
        export_policy(tmp, args.reference, "frozen")
        export_policy(tmp, args.candidate, "candidate")
        sys.path.insert(0, tmp)
        with ProcessPoolExecutor(args.workers) as pool:
            counts = sum(pool.map(partial(compare, repetitions=args.repetitions),
                                  range(args.start, args.start + args.boards)), Counter())
    print(args.boards, "boards", args.repetitions, "paired continuations per changed position", counts)
