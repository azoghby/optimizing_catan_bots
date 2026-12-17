"""Mine Expert disagreements in Fast self-play and check them with fresh futures."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path

from catanatron import Game, Color
from catanatron.game import TURNS_LIMIT
from catanatron.state_functions import get_actual_victory_points

from bots.v20 import Fast, Expert, candidates, search, select
from experiments.midgame_world import branch_wins
from .eval_midgame_corpus import stable_seed
from .v20_seeds import reserve


def mine(task):
    seed, futures = task
    game = Game([Fast(c) for c in Color], seed=seed)
    checks, forks = 0, []
    while not game.winning_color() and game.state.num_turns < TURNS_LIMIT:
        actor = game.state.current_player()
        base = actor.decide(game, game.playable_actions)
        choices = candidates(game, base)
        if choices:
            checks += 1
            samples = search(game, choices, Expert.worlds, Expert.rounds, float("inf"))
            index = select(samples)
            if index:
                move = len(game.state.action_records)
                alternative = choices[index][0]
                outcomes = [branch_wins(game, [base, alternative],
                                        stable_seed("v20-audit", seed, move, i), policy_cls=Fast)
                            for i in range(futures)]
                forks.append(dict(move=move, points=get_actual_victory_points(game.state, actor.color),
                                  seat=actor.color.name, base=base.action_type.name,
                                  alternative=alternative.action_type.name, deltas=samples[index],
                                  outcomes=outcomes))
        game.execute(base)
    if game.winning_color() is None:
        raise RuntimeError(f"Unfinished game {seed}")
    return dict(seed=seed, checks=checks, forks=forks, moves=len(game.state.action_records))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=int, default=21000000)
    parser.add_argument("--boards", type=int, default=128)
    parser.add_argument("--futures", type=int, default=4)
    parser.add_argument("--workers", type=int, default=6)
    args = parser.parse_args()
    if min(vars(args).values()) < 1:
        parser.error("Expected positive values")
    folder = Path(".local/v20")
    with reserve(folder, "forks", args.start, args.boards) as (_, out), ProcessPoolExecutor(args.workers) as pool:
        for row in pool.map(mine, [(args.start+i, args.futures) for i in range(args.boards)]):
            print(json.dumps(row), file=out, flush=True)


if __name__ == "__main__":
    main()
