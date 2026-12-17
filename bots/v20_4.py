"""Gate speculative Expert switches with estimates from paired continuations."""
from math import tanh
from catanatron.state_functions import get_actual_victory_points
from .midgame_policy import KINDS
from .v20 import select
from .v20_2 import Expert22


def features(base, alternative, points, deltas):
    n = len(deltas)
    return [1., (points-6)/2, sum(tanh(d) for d in deltas)/n,
            sum(d > 0 for d in deltas)/n, min(deltas)/10, max(deltas)/10,
            *[int(kind.name == base) for kind in KINDS],
            *[int(kind.name == alternative) for kind in KINDS]]


def trust(weights, x):
    # With weak or unstable support, keep Fast.
    votes = [sum(a*b for a, b in zip(w, x, strict=True)) for w in weights]
    return bool(votes) and sum(v > 0 for v in votes) >= .75 * len(votes)


class Expert24(Expert22):
    LABEL = "Expert 20.4"
    weights = ()

    def choose_search(self, game, choices, samples):
        index = select(samples)
        if not index or len(samples[0]) < self.worlds:
            return 0
        x = features(choices[0][0].action_type.name, choices[index][0].action_type.name,
                     get_actual_victory_points(game.state, self.color), samples[index])
        return index if trust(self.weights, x) else 0
