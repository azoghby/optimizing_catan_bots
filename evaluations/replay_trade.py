"""Compare a saved Fast decision with TurnPlanner in paired, resampled worlds."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache, partial
import json
from pathlib import Path

from bots.turn_planner import TurnPlanner
from bots.v20_negotiation import Fast211
from browser.engine import action_record_from_json, restore
from catanatron.models.enums import ActionType as T
from experiments.midgame_world import branch_wins
from .decision_audit import report


def disagreements(path):
    """Find own-turn forks in a recorded game without following either new policy."""
    doc = json.loads(path.read_text())
    game = restore(doc, "0")
    policies = {c: (Fast211(c), TurnPlanner(c)) for c in game.state.colors}
    for index, entry in enumerate(doc["head"]["action_records"]):
        if any(a.action_type == T.END_TURN for a in game.playable_actions):
            hero = game.state.current_color()
            before, after = (bot.decide(game, game.playable_actions) for bot in policies[hero])
            if before != after:
                yield dict(index=index, seat=hero.value, fast=before.action_type.name,
                           planner=after.action_type.name)
        record = action_record_from_json(entry)
        game.execute(record.action, validate_action=False, action_record=record)


@lru_cache(maxsize=1)
def position(path, index):
    game = restore(json.loads(Path(path).read_text()), str(index))
    hero = game.state.current_color()
    moves = tuple(policy(hero).decide(game, game.playable_actions) for policy in (Fast211, TurnPlanner))
    if moves[0] == moves[1]:
        raise ValueError("Both policies picked the same move")
    return game, moves


def trial(seed, path, index):
    game, moves = position(path, index)
    return branch_wins(game, moves, seed, policy_cls=Fast211)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("save", type=Path)
    parser.add_argument("index", type=int, nargs="?", help="Completed actions before the decision. Omit to list forks.")
    parser.add_argument("--seed", type=int, default=33400000)
    parser.add_argument("--worlds", type=int, default=64)
    parser.add_argument("--workers", type=int, default=5)
    args = parser.parse_args()
    if min(args.worlds, args.workers) < 1:
        parser.error("Use positive counts")
    if args.index is None:
        for fork in disagreements(args.save):
            print(json.dumps(fork))
        raise SystemExit
    _, choices = position(args.save, args.index)
    print(*choices, sep="\n", flush=True)
    with ProcessPoolExecutor(args.workers) as pool:
        sample = partial(trial, path=args.save, index=args.index)
        print(json.dumps(report(list(pool.map(sample, range(args.seed, args.seed + args.worlds))))))
