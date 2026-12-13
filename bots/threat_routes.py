"""Plausible finishing actions from an observer's board and card estimates."""
from math import comb

from .land_strategy import CITY, DEVELOPMENT, SETTLEMENT, LandPlan
from catanatron.models.enums import RESOURCES


def forecast_route(board, seat, table):
    """Rank single scoring routes, conditional on the rival winning soon."""
    pool = table.unseen_development
    forecast = seat.forecast
    if not forecast or not pool or not sum(pool):
        return "unknown"
    unseen = sum(pool)
    held = min(seat.dev_count, unseen)
    gap = table.target_points - seat.points
    # Each possibility includes the held VP and the unseen non-VP cards.
    # In an ongoing game the held VP alone cannot already reach the target.
    hidden = [(n, comb(pool[1], n) * comb(unseen - pool[1], held - n))
              for n in range(min(pool[1], held, gap - 1) + 1)]
    total = sum(weight for _, weight in hidden)
    if not total:
        return "unknown"

    hand = forecast.hand
    plan = LandPlan(seat.color, hand, board, table, dict(zip(RESOURCES, forecast.rates)))
    options = {}

    def readiness(cost):
        return 1 / (1 + forecast.delay(hand, cost) / 3) ** 2

    def credit(name, value, points):
        chance = sum(w for n, w in hidden if n + points >= gap) / total
        options[name] = value * chance

    if plan.settlements and plan.cities < 4:
        credit("BUILD_CITY", readiness(CITY), 1)
    if plan.settlements < 5:
        cost = SETTLEMENT if plan.sites else plan.expansion_cost()
        if cost:
            credit("BUILD_SETTLEMENT", readiness(cost), 1)
    def action_card_finish(card):
        # The same card cannot be both a hidden point and a Knight or Road
        # Building. Condition its identity on the number of held VP cards.
        non_vp = unseen - pool[1]
        return sum(w * (1 - comb(non_vp - pool[card], held - n) / comb(non_vp, held - n))
                   for n, w in hidden if w and n + 2 >= gap) / total

    if plan.award_cost:
        road = readiness(plan.award_cost)
        credit("BUILD_ROAD", road, 2)
        options["BUILD_ROAD"] += (1 - road) * action_card_finish(2)
    army_target = max([3] + [s.knights + 1 for s in table.seats if s.has_army])
    if not seat.has_army and seat.knights + 1 >= army_target:
        options["PLAY_KNIGHT_CARD"] = action_card_finish(0)
    undealt = unseen - sum(s.dev_count for s in table.seats if s.color != table.turn_color)
    if undealt > 0 and unseen > held:
        options["BUY_DEVELOPMENT_CARD"] = readiness(DEVELOPMENT) * sum(
            w * (pool[1] - n) / (unseen - held) for n, w in hidden if n + 1 >= gap) / total
    return max(options, key=options.get) if any(options.values()) else "multiple actions"
