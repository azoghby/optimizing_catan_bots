"""Estimate the purchase denied by a block, using public hand particles only."""

from collections import Counter, defaultdict
from functools import lru_cache

from catanatron.models.enums import RESOURCES

from .race_search import scoring_routes


def gap(cards, cost, ratios, bank):
    """Shortfall after whole port exchanges, reserving the recipe first."""
    deficit = exports = importable = 0
    for i, need in enumerate(cost):
        extra = cards[i] - need
        if extra >= 0:
            exports += extra // ratios[i]
        else:
            deficit -= extra
            importable += min(-extra, bank[i])
    return deficit - min(exports, importable)


def readiness(cards, routes, ratios, bank):
    # Re-plan after each possible roll. Credit the best route once, even
    # when the same wheat could be used for several different purchases.
    return max(
        (
            value * (1.0, 0.52, 0.21, 0.07, 0.0)[min(4, gap(cards, cost, ratios, bank))]
            for cost, value in routes
        ),
        default=0.0,
    )


def block_adjustments(board, table, hero):
    payouts = defaultdict(Counter)
    tiles = {}
    for coord, tile in board.map.land_tiles.items():
        if not tile.resource:
            continue
        resource = RESOURCES.index(tile.resource)
        units = Counter()
        for node in tile.nodes.values():
            if node in board.buildings:
                c, kind = board.buildings[node]
                units[c] += 2 if kind == "CITY" else 1
        for c, n in units.items():
            payouts[tile.number][c, resource] += n
        tiles[coord] = tile.number, resource, units

    bank = table.bank or (19,) * 5
    rivals = [s for s in table.seats if s.color != hero and s.forecast]
    peak = max((s.threat for s in rivals), default=0)
    result = {}
    for seat in rivals:
        c = seat.color
        if not seat.hand_worlds:
            continue
        routes = list(scoring_routes(board, seat))
        if table.unseen_development and sum(table.unseen_development) > sum(
            s.dev_count for s in rivals
        ):
            routes.append(((0, 0, 1, 1, 1), 0.5))
        # A development card can stand for a hidden point. Use the existing
        # public threat estimate rather than treating every card as a point.
        urgency = min(1.0, max(0.0, (peak - table.target_points + 4) / 2))
        priority = 1 - urgency * min(0.55, 0.23 * (peak - seat.threat))
        hands = Counter(map(tuple, seat.hand_worlds))

        @lru_cache(None)
        def value(
            income, stock, hands=hands, routes=routes, ratios=seat.forecast.ratios
        ):
            return sum(
                n
                * readiness(
                    tuple(a + b for a, b in zip(hand, income)), routes, ratios, stock
                )
                for hand, n in hands.items()
            ) / max(1, sum(hands.values()))

        for coord, (number, resource, units) in tiles.items():
            if not units[c]:
                continue
            # Both versions of this number pay all other hexes. Recheck the
            # bank separately: blocking one city may end a resource shortage.
            totals = payouts[number]
            values = []
            for blocked in (False, True):
                income, stock = [], []
                for i, available in enumerate(bank):
                    drop = blocked and i == resource
                    demand = sum(n for (_, j), n in totals.items() if i == j) - (
                        sum(units.values()) if drop else 0
                    )
                    paid = totals[c, i] - (units[c] if drop else 0)
                    income.append(paid if available >= demand else 0)
                    stock.append(
                        available - demand if available >= demand else available
                    )
                values.append(value(tuple(income), tuple(stock)))
            result[coord, c] = priority, values[0] - values[1]
    return result
