"""Replay the four changed v_17 outcomes through the exact mixed-table gate."""
import os
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from catanatron import Color, Game
from catanatron.models.enums import ActionType as T
from catanatron.models.player import Player
from catanatron.state_functions import get_actual_victory_points, get_largest_army, get_longest_road_color
from evaluations import eval_midgame_gate as gate
from versions import export_policy


CASES = {
    # First different move, road, site, candidate win.
    928091: (354, (37, 38), 39, False),
    928117: (241, (25, 26), 26, True),
    928149: (416, (43, 47), 43, True),
    928345: (272, (32, 33), 32, False),
}


def awards(state):
    return tuple(c.name if c else "vacant" for c in (
        get_longest_road_color(state), get_largest_army(state)[0]))


def trace(game, actor, move, target):
    replay = Game([Player(c) for c in Color], seed=game.seed)
    turns = 0
    follow = None
    next_legal = None
    for i, record in enumerate(game.state.action_records, 1):
        a = record.action
        before = awards(replay.state)
        if turns == 1 and next_legal is None and target in replay.playable_actions:
            next_legal = i
        if i == move:
            print("  Start", actor.name, get_actual_victory_points(replay.state, actor),
                  "points, road and army", *before)
        replay.execute(a, validate_action=False, action_record=record)
        if i < move:
            continue
        after = awards(replay.state)
        if a.color == actor and a.action_type == T.END_TURN:
            turns += 1
        if a == target:
            follow = (i, turns)
        if (before != after or replay.winning_color() or
                a.color == actor and a.action_type in (T.BUILD_ROAD, T.BUILD_SETTLEMENT, T.BUILD_CITY)):
            changes = [f"{label} {old} -> {new}" for label, old, new in
                       zip(("road", "army"), before, after) if old != new]
            print(f"  move {i}, own turns ended {turns}, {a.color.name} {a.action_type.name}",
                  a.value, *changes)
    if replay.winning_color() != game.winning_color():
        raise RuntimeError("Winner changed on replay")
    print("  First legal move for exact target on next own turn", next_legal)
    print("  Exact follow-up (move, own turns ended)", follow, "winner", game.winning_color().name,
          "reviewed seat points", get_actual_victory_points(game.state, actor))


def review(seed):
    games = []

    def capture(*args, **kwargs):
        game = Game(*args, **kwargs)
        games.append(game)
        return game

    with patch.object(gate, "Game", capture):
        _, seat, wins, _ = gate.evaluate((seed - 928000, seed, "candidate",
                                          ("v_16", "v_17"), "road_site_candidate"))
    _, _, baseline, candidate = games
    actor = baseline.state.colors[seat]
    move, edge, site, win = CASES[seed]
    old, new = (g.state.action_records for g in (baseline, candidate))
    road, house = old[move - 1].action, new[move - 1].action
    if (old[:move - 1] != new[:move - 1] or wins[1:] != [1 - win, int(win)]
            or road.color != actor or house.color != actor
            or road.action_type != T.BUILD_ROAD or tuple(sorted(road.value)) != edge
            or house.action_type != T.BUILD_SETTLEMENT or house.value != site):
        raise RuntimeError(f"Unexpected divergence or result on {seed}")
    print(seed, "v_17")
    trace(baseline, actor, move, house)
    print(seed, "candidate")
    trace(candidate, actor, move, road)


if __name__ == "__main__":
    if os.environ.get("PYTHONHASHSEED") != "0":
        os.execve(sys.executable, sys.orig_argv, {**os.environ, "PYTHONHASHSEED": "0"})
    with TemporaryDirectory() as directory:
        export_policy(directory, "28483a1", "frozen_candidate")
        names = {name for table in gate.TABLES for name, _ in table} | {"v_16", "v_17"}
        for name in sorted(names - {"upstream_weighted_random"}):
            export_policy(directory, name, "frozen_" + name)
        sys.path.insert(0, directory)
        for seed in CASES:
            review(seed)
