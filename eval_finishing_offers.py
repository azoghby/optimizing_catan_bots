"""Replay the first different nine-point offer on each frozen board through the turn."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import os
import random
import sys
from tempfile import TemporaryDirectory

from catanatron import Color, Game
from catanatron.game import TURNS_LIMIT
from catanatron.models.enums import ActionType as T
from catanatron.state_functions import get_actual_victory_points
from versions import export_policy


def finish_turn(game, move, hero_policy, opponent):
    branch = game.copy()
    branch.random = branch.state.random = random.Random()
    branch.random.setstate(game.random.getstate())
    hero = move.color
    branch.state.players = [(hero_policy if c == hero else opponent)(c) for c in branch.state.colors]
    confirmed = False
    while True:
        branch.execute(move)
        confirmed |= move.action_type == T.CONFIRM_TRADE
        if branch.winning_color() or move.action_type == T.END_TURN:
            return int(branch.winning_color() == hero), int(confirmed)
        move = branch.state.current_player().decide(branch, branch.playable_actions)


def compare(seed):
    from previous.player import BotPlayer as Previous
    from candidate.player import BotPlayer as Candidate

    game = Game([Previous(c) for c in Color], seed=seed)
    new = {c: Candidate(c) for c in Color}
    result = Counter()
    while not game.winning_color() and game.state.num_turns < TURNS_LIMIT:
        actor = game.state.current_player()
        legal = game.playable_actions
        old = actor.decide(game, legal)
        if (get_actual_victory_points(game.state, actor.color) == game.vps_to_win - 1
                and any(a.action_type == T.END_TURN for a in legal)):
            offer = new[actor.color].decide(game, legal)
            if offer.action_type == T.OFFER_TRADE and offer != old:
                old_win, old_deal = finish_turn(game, old, Previous, Previous)
                new_win, new_deal = finish_turn(game, offer, Candidate, Previous)
                result.update(changes=1, previous_wins=old_win, candidate_wins=new_win,
                              previous_deals=old_deal, candidate_deals=new_deal,
                              gained=int(new_win > old_win), lost=int(new_win < old_win))
                break
        game.execute(old)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--reference", default="v_14")
    p.add_argument("--candidate", required=True)
    p.add_argument("--start", type=int, default=539000)
    p.add_argument("--boards", type=int, default=180)
    p.add_argument("--workers", type=int, default=4)
    args = p.parse_args()
    if args.boards < 1 or args.workers < 1:
        p.error("use positive counts")
    if os.environ.get("PYTHONHASHSEED") != "0":
        os.execve(sys.executable, [sys.executable, *sys.argv], {**os.environ, "PYTHONHASHSEED": "0"})
    with TemporaryDirectory() as tmp:
        export_policy(tmp, args.reference, "previous")
        export_policy(tmp, args.candidate, "candidate")
        sys.path.insert(0, tmp)
        with ProcessPoolExecutor(args.workers) as pool:
            counts = sum(pool.map(compare, range(args.start, args.start + args.boards)), Counter())
    print(args.boards, "boards;", {key:counts[key] for key in (
        "changes", "previous_wins", "candidate_wins", "previous_deals", "candidate_deals", "gained", "lost")})
