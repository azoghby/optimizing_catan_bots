"""Test each challenger seat separately, sharing the identical prefix of four pairs."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from random import Random

from catanatron import Color, Game
from catanatron.models.enums import ActionType as T
from catanatron.state_functions import get_actual_victory_points
from bots.last_point import Fast211, LastPoint


def paired_board(seed):
    game = Game([Fast211(c) for c in Color], seed=seed)
    changed = {}

    def decide(player, game, actions):
        move = player.decide(game, actions)
        hero = player.color
        if (move.action_type != T.END_TURN or hero in changed
                or get_actual_victory_points(game.state, hero) != game.vps_to_win - 1
                or not any(a.action_type == T.MARITIME_TRADE for a in actions)):
            return move
        alternative = LastPoint(hero).decide(game, actions)
        if alternative == move:
            return move
        # Game.copy shares the RNG and player objects. Branching must never
        # advance the baseline stream or write to the other seats' memories.
        trial = game.copy()
        trial.random = trial.state.random = Random()
        trial.random.setstate(game.random.getstate())
        trial.state.players = [(LastPoint if c == hero else Fast211)(c) for c in game.state.colors]
        trial.execute(alternative)
        winner = trial.play()
        if winner is None:
            raise RuntimeError(f"Unfinished candidate on {seed}")
        changed[hero] = winner == hero
        return move

    winner = game.play(decide_fn=decide)
    if winner is None:
        raise RuntimeError(f"Unfinished baseline on {seed}")
    return dict(seed=seed, pairs=len(changed), gained=sum(w and c != winner for c,w in changed.items()),
                lost=int(winner in changed and not changed[winner]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=33700000)
    parser.add_argument("--boards", type=int, default=256)
    parser.add_argument("--workers", type=int, default=7)
    args = parser.parse_args()
    with ProcessPoolExecutor(args.workers) as pool:
        for row in pool.map(paired_board, range(args.seed, args.seed + args.boards)):
            print(json.dumps(row), flush=True)
