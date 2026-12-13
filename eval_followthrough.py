"""Measure whether a proposed second purchase actually happens in paired games."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import os
import sys
from tempfile import TemporaryDirectory

from catanatron import Color, Game
from catanatron.models.enums import ActionType as T
from eval_midgame_corpus import stable_seed
from experiments.midgame_world import branch_wins
from road_site_candidate import reconsider, road_context
from versions import export_policy


def observe(actions, target):
    """Track exact and substitute purchases up to the end of the next own turn."""
    turn = 0
    result = {"branches"}
    for action in actions:
        if action.color != target.color:
            continue
        if action.action_type == T.END_TURN:
            turn += 1
            if turn == 2:
                break
        elif action.action_type == target.action_type:
            result.add("family")
            if action == target:
                result.add("exact")
                result.add("same_turn" if not turn else "next_turn")
    return result


def audit(seed):
    from frozen_audit.player import BotPlayer
    game = Game([BotPlayer(c) for c in Color], seed=seed)
    counts = Counter()
    while not game.winning_color():
        actor = game.state.current_player()
        move = actor.decide(game, game.playable_actions)
        other = reconsider(game, move)
        if other != move:
            break
        game.execute(move)
    else:
        return counts
    index = len(game.state.action_records)
    counts["boards"] = 1
    counts[road_context(game, move)] = 1

    def capture(first, branch):
        name, target = ("road", other) if first == move else ("site", move)
        actions = (r.action for r in branch.state.action_records[index + 1:])
        for key in observe(actions, target):
            counts[name, key] += 1
        counts[name, "wins"] += int(branch.winning_color() == actor.color)

    for sample in range(8):
        branch_wins(game, [move, other], stable_seed("follow-through", seed, index, sample),
                    policy_cls=BotPlayer, on_finish=capture)
    return counts


if __name__ == "__main__":
    if os.environ.get("PYTHONHASHSEED") != "0":
        os.execve(sys.executable, [sys.executable, *sys.argv], {**os.environ, "PYTHONHASHSEED": "0"})
    with TemporaryDirectory() as folder:
        export_policy(folder, "v_17", "frozen_audit")
        sys.path.insert(0, folder)
        with ProcessPoolExecutor(5) as pool:
            totals = sum(pool.map(audit, range(941000, 941100)), Counter())
        print(totals)
