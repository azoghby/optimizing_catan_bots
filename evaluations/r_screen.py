"""Paired opening test. Skip identical continuations only for a one-pick intervention."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path

from catanatron.models.enums import ActionType as T
from .goal_rlearn import Candidate
from .goal_v2sites import Candidate as Sites


class Unchanged(Exception):
    pass


class Compared(Candidate):
    def decide(self, game, playable_actions):
        move = super().decide(game, playable_actions)
        if (game.state.is_initial_build_phase and move.action_type == T.BUILD_SETTLEMENT
                and 4 <= len(game.state.board.buildings) < 8):
            if move == Sites(self.color).decide(game, playable_actions):
                raise Unchanged
        return move


def compare(seed):
    from .hexbridge.local import run
    from .goal_arena import Mixed, Normal
    from .v2field import field_for
    from .ranked_field import field_for as resistant
    seat = seed % 4
    field = ("normal", "mixed", "transfer", "resistant")[seed//4 % 4]
    rivals = dict(normal=Normal, mixed=Mixed, transfer=field_for(seed, seat),
                  resistant=resistant(seed, seat))[field]
    row = dict(seed=seed, seat=seat, field=field)

    def play(policy):
        result = run(seed, "expert", seat, hero_policy=policy, rival_policy=rivals,
                     matched=True, action_limit=6000)
        return int(result["hero"] == result["winner"]), result["hero_max_ms"]
    try:
        row["learn"], row["learn_ms"] = play(Compared)
    except Unchanged:
        return dict(row, changed=False, delta=0)
    row["sites"], row["sites_ms"] = play(Sites)
    return dict(row, changed=True, delta=row["learn"] - row["sites"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("start", type=int)
    p.add_argument("count", type=int)
    p.add_argument("output", type=Path)
    p.add_argument("--workers", type=int, default=2)
    a = p.parse_args()
    with a.output.open("x") as out, ProcessPoolExecutor(a.workers) as pool:
        for r in pool.map(compare, range(a.start, a.start + a.count)):
            print(json.dumps(r), file=out, flush=True)
