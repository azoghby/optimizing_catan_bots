"""Sample one changed city placement per independent v_17 self-play board."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
import json
from pathlib import Path
from random import Random
import sys
from tempfile import TemporaryDirectory

import numpy as np
from catanatron import Color, Game
from catanatron.game import TURNS_LIMIT
from catanatron.models.enums import ActionType as T
from catanatron.state_functions import get_player_freqdeck

from .eval_midgame_corpus import stable_seed
from experiments.midgame_world import branch_wins
from versions import export_policy


def assess(seed, worlds):
    from city_reference.player import BotPlayer
    from city_policy.city_followup import city_options
    game = Game([BotPlayer(c) for c in Color], seed=seed)
    rng = Random(stable_seed("city-sample", seed))
    count = 0
    case = None
    while not game.winning_color() and game.state.num_turns < TURNS_LIMIT:
        seat = game.state.current_player()
        old = seat.decide(game, game.playable_actions)
        if old.action_type == T.BUILD_CITY:
            choices = city_options(game, old, game.playable_actions)
            if choices:
                new, value = max(choices, key=lambda item: item[1])
                original = dict(choices)[old]
                if value > original + .06:
                    count += 1
                    if rng.randrange(count) == 0:
                        case = (game.copy(), old, new, original, value)
        game.execute(old)
    if not game.winning_color():
        raise RuntimeError(f"Source board {seed} unfinished")
    if not case:
        return dict(seed=seed, count=0)
    pos, old, new, original, value = case
    wins = [0, 0]
    purchases = {old: 0, new: 0}
    start = len(pos.state.action_records) + 1

    def record_purchase(first, branch):
        turns_ended = 0
        for record in branch.state.action_records[start:]:
            move = record.action
            if move.color != first.color:
                continue
            if move.action_type in (T.BUILD_CITY, T.BUILD_SETTLEMENT, T.BUY_DEVELOPMENT_CARD):
                purchases[first] += 1
                break
            if move.action_type == T.END_TURN:
                turns_ended += 1
                if turns_ended == 2:
                    break

    for i in range(worlds):
        results = branch_wins(pos, (old,new), stable_seed("city-world", seed, i),
                              policy_cls=BotPlayer, on_finish=record_purchase)
        wins = [a+b for a,b in zip(wins, results)]
    def tiles(node):
        return [(t.resource, t.number) for t in pos.state.board.map.adjacent_tiles[node] if t.resource]
    return dict(seed=seed, count=count, move=len(pos.state.action_records)+1, hand=list(get_player_freqdeck(pos.state, old.color)),
                nodes=[old.value, new.value], tiles=[tiles(old.value), tiles(new.value)],
                access=[original, value], wins=wins, purchases=[purchases[old], purchases[new]])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--start", type=int, default=856000)
    p.add_argument("--boards", type=int, default=128)
    p.add_argument("--worlds", type=int, default=12)
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--output", type=Path)
    args = p.parse_args()
    if min(args.boards, args.worlds, args.workers) < 1:
        p.error("counts must be positive")
    with TemporaryDirectory() as directory:
        export_policy(directory, "v_17", "city_reference")
        export_policy(directory, "d05c9be", "city_policy")
        sys.path.insert(0, directory)
        try:
            with ProcessPoolExecutor(args.workers) as pool:
                rows = list(pool.map(partial(assess, worlds=args.worlds), range(args.start,args.start+args.boards)))
        finally:
            sys.path.remove(directory)
    if args.output:
        args.output.write_text("".join(json.dumps(r)+"\n" for r in rows))
    sample = [r["wins"] for r in rows if r["count"]]
    print(f"{len(rows)} finished boards, {sum(r['count'] for r in rows)} changed decisions across {len(sample)} boards")
    if sample:
        print("Purchases by end of next own turn", np.sum([r["purchases"] for r in rows if r["count"]], axis=0))
        wins = np.array(sample)
        delta = (wins[:,1]-wins[:,0])/args.worlds
        bounds = np.quantile(np.random.default_rng(7984).choice(delta,(5000,len(delta))).mean(axis=1), [.025,.975])
        print("Old and new wins", wins.sum(axis=0), "paired difference", delta.mean(), "95% board interval", bounds)


if __name__ == "__main__":
    main()
