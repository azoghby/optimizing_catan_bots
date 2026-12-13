"""One-round build probabilities conditional on the current board staying in place."""
from functools import lru_cache
from itertools import combinations_with_replacement
from math import factorial

import numpy as np
from catanatron.models.enums import RESOURCES


@lru_cache(maxsize=4)
def roll_outcomes(rolls):
    """Multinomial weights for unordered rolls of two fair dice."""
    counts = []
    weights = []
    frequency = np.array([6 - abs(7 - n) for n in range(2, 13)]) / 36
    for outcome in combinations_with_replacement(range(11), rolls):
        row = [outcome.count(i) for i in range(11)]
        probability = factorial(rolls)
        for i in set(outcome):
            probability *= frequency[i] ** row[i] / factorial(row[i])
        counts.append(row)
        weights.append(probability)
    return np.array(counts, dtype=np.int16), np.array(weights)


@lru_cache(maxsize=128)
def production_outcomes(payouts, rolls):
    counts, probabilities = roll_outcomes(rolls)
    return counts @ np.array(payouts, dtype=np.int16), probabilities


class RoundForecast:
    def __init__(self, board, color, rolls):
        payouts = [[0] * 5 for _ in range(11)]
        for node, (owner, kind) in board.buildings.items():
            if owner != color:
                continue
            for tile in board.map.adjacent_tiles[node]:
                if tile.resource and tile is not board.map.land_tiles[board.robber_coordinate]:
                    payouts[tile.number - 2][RESOURCES.index(tile.resource)] += 2 if kind == "CITY" else 1
        self.income, self.probabilities = production_outcomes(tuple(map(tuple, payouts)), rolls)
        ports = board.get_player_port_resources(color)
        self.rates = np.array([2 if r in ports else 3 if None in ports else 4 for r in RESOURCES])

    def chance(self, hand, cost):
        """Probability of funding the build by then, including legal-ratio imports.

        Conditions on continued access to the site, import stock and production.
        A seven contributes zero production. Discards and theft are separate risks.
        """
        surplus = self.income + np.asarray(hand) - cost
        imports = np.maximum(-surplus, 0).sum(axis=1)
        exports = (np.maximum(surplus, 0) // self.rates).sum(axis=1)
        return float(self.probabilities[exports >= imports].sum())
