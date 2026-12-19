"""Compare one Fast opening placement with a legal high-production alternative."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from math import comb
import json

from catanatron import Color, Game
from catanatron.serialization import action_to_json
from bots.v20_negotiation import Fast211
from browser.review import alternative, site
from experiments.midgame_world import branch_wins
from .eval_midgame_corpus import stable_seed


def opening(seed, move):
    game = Game([Fast211(c) for c in Color], seed=seed)
    for _ in range(move-1):
        game.play_tick()
    chosen = game.state.current_player().decide(game, game.playable_actions)
    other = alternative(game, chosen)
    if other is None:
        raise ValueError("No eligible placement")
    return game, (chosen, other)


def trial(task):
    seed, move, index = task
    game, choices = opening(seed, move)
    return branch_wins(game, choices, stable_seed("opening-review", seed, move, index), policy_cls=Fast211)


def report(pairs):
    gained = sum(b > a for a,b in pairs)
    lost = sum(a > b for a,b in pairs)
    n = gained + lost
    p = min(1., 2*sum(comb(n, k) for k in range(min(gained,lost)+1))/2**n)
    return dict(pairs=len(pairs), wins=list(map(sum,zip(*pairs))), gained=gained, lost=lost,
                unchanged=len(pairs)-n, two_sided_sign_p=p)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--move", type=int, choices=range(1,16,2), required=True)
    ap.add_argument("--worlds", type=int, default=48)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--offset", type=int, default=0)
    args = ap.parse_args()
    if min(args.worlds, args.workers) < 1 or args.offset < 0:
        ap.error("Use positive counts")
    game, actions = opening(args.seed, args.move)
    with ProcessPoolExecutor(args.workers) as pool:
        pairs = list(pool.map(trial, [(args.seed,args.move,i) for i in range(args.offset, args.offset + args.worlds)]))
    print(json.dumps(dict(seed=args.seed, move=args.move, offset=args.offset,
        choices=[dict(action=action_to_json(a), **site(game.state.board,a.value)) for a in actions],
        **report(pairs)), indent=2))
