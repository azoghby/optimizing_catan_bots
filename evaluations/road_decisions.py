"""One seat at a time: did changing a pass help that player win?

Run a baseline game once. For each seat, until its first changed pass the
single-seat trial is identical. Replay only those seeds with a divergence
from scratch, so no random generators or policy memory are shared.
"""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

from catanatron import Color, Game
from catanatron.models.enums import ActionType as T

from bots.practice import Normal
from bots.endgame import RoadGuard
from evaluations.endgame_pairs import GuardNormal


class RecordPass(Normal):
    def decide(self, *args):
        self.base = super().decide(*args)
        return self.base


class ObserveGuard(RoadGuard, RecordPass):
    """Evaluate both alternatives using the same persistent observer."""
    def decide(self, *args):
        alternative = super().decide(*args)
        self.alternative = alternative if alternative != self.base else None
        return self.base


def compare(seed):
    changes = {}

    def baseline(player, game, actions):
        player.alternative = None
        move = player.decide(game, actions)
        if player.alternative and move.action_type == T.END_TURN:
            changes.setdefault(player.color, (len(game.state.action_records), player.alternative))
        return move

    original = Game([ObserveGuard(c) for c in Color], seed=seed).play(decide_fn=baseline)
    if original is None:
        raise RuntimeError(f"Unfinished baseline on {seed}")
    rows = []
    for color, (index, expected) in changes.items():
        players = [(GuardNormal if c == color else Normal)(c) for c in Color]
        trial = Game(players, seed=seed)
        for _ in range(index):
            trial.play_tick()
        if trial.play_tick().action != expected:
            raise RuntimeError(f"Replay mismatch on {seed} move {index}")
        winner = trial.play()
        if winner is None:
            raise RuntimeError(f"Unfinished trial on {seed}")
        rows.append((color.value, index, expected.action_type.name,
                     original.value, winner.value, int(winner == color) - int(original == color)))
    return seed, rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=int, default=62500000)
    parser.add_argument("--boards", type=int, default=512)
    parser.add_argument("--workers", type=int, default=6)
    args = parser.parse_args()
    scores = Counter()
    with ProcessPoolExecutor(args.workers) as pool:
        for seed, rows in pool.map(compare, range(args.start, args.start+args.boards)):
            for row in rows:
                print(seed, *row, flush=True)
                scores[row[-1]] += 1
    print(f"{args.boards} boards, {sum(scores.values())} changed seats, "
          f"{scores[1]} wins gained, {scores[-1]} wins lost")
