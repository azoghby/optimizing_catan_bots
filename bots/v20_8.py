"""Keep the hand with the best expected build at the next opportunity."""
from itertools import product
from math import prod

import numpy as np
from catanatron.models.enums import ActionType as T, RESOURCES
from .discard import choose_discard
from .intelligence import production_rates
from .land_strategy import LandPlan
from .production_forecast import production_outcomes
from .v20_5 import Fast25


def preserve(land, actions, owed):
    base = choose_discard(land, actions, owed)
    hand = tuple(land.hand)
    table = land.table
    colors = [s.color for s in table.seats]
    rolls = (colors.index(land.color)-colors.index(table.turn_color)) % 4
    # Own seven has no intervening income. Bound pathological hands.
    if not rolls or prod(x+1 for x in hand) > 1500:
        return base
    kept = [h for h in product(*(range(x+1) for x in hand)) if sum(h) == sum(hand)-owed]
    if len(kept) < 2:
        return base
    # The robber must leave its old tile. Estimate unblocked income because
    # its destination is unknown. This also assumes sufficient bank stock.
    payout = [[0]*5 for _ in range(11)]
    for n, kind in land.own.items():
        for tile in land.board.map.adjacent_tiles[n]:
            if tile.resource:
                payout[tile.number-2][RESOURCES.index(tile.resource)] += 1+(kind == "CITY")
    income, probabilities = production_outcomes(tuple(map(tuple, payout)), rolls)
    rates = np.array([2 if r in land.ports else 3 if None in land.ports else 4 for r in RESOURCES])
    hands = np.array(kept)
    future = hands[:, None, :] + income
    utility = np.zeros(future.shape[:2])
    for cost, benefit in land.goals:
        delta = future - cost
        ready = (np.maximum(delta, 0)//rates).sum(axis=2) >= np.maximum(-delta, 0).sum(axis=2)
        utility = np.maximum(utility, ready * benefit)
    scores = utility @ probabilities
    best = int(scores.argmax())
    # Compare against every completion still possible after Fast's first discard.
    i = RESOURCES.index(base.value)
    if scores[best] <= scores[hands[:, i] < hand[i]].max() + .1:
        return base
    return next(a for a in actions if kept[best][RESOURCES.index(a.value)] < hand[RESOURCES.index(a.value)])


class Fast28(Fast25):
    LABEL = "Fast 20.8"

    @staticmethod
    def select_move(color, hand, board, actions, offered, table):
        if (actions[0].action_type == T.DISCARD_RESOURCE and table.discards_owed
                and table.target_points == 10 and len(table.seats) == 4):
            rates = production_rates(board, [s.color for s in table.seats])[color]
            land = LandPlan(color, hand, board, table, dict(zip(RESOURCES, rates)))
            return preserve(land, actions, table.discards_owed)
        return Fast25.select_move(color, hand, board, actions, offered, table)
