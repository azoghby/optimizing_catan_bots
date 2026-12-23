"""Evaluate production denial after the proposed theft, using public particles."""

from collections import Counter, defaultdict
from dataclasses import replace

from catanatron.models.enums import RESOURCES, ActionType as T

from bots.intelligence import production_rates, robber_scores
from bots.land_strategy import LandPlan
from bots.practice import Expert
from bots.race_search import finish_risk, scoring_routes
from bots.robber_plan import gap


def after_theft(worlds):
    """Weight by card multiplicity. All particles have the public hand size."""
    results = Counter()
    for cards, frequency in Counter(worlds).items():
        for i, count in enumerate(cards):
            if count:
                left = list(cards)
                left[i] -= 1
                results[tuple(left)] += count * frequency
    return tuple(results.elements())


def interrupted(worlds, remaining, routes, ratios, bank):
    """Expected immediately affordable points removed, including port escapes."""
    def points(hands):
        total = 0.
        for cards, count in Counter(hands).items():
            best = max((value for cost, value in routes
                        if gap(cards, cost, ratios, bank) == 0), default=0.)
            total += count * best
        return total / len(hands)
    return points(worlds) - points(remaining)


def conditional_block(board, hero, table, victim):
    """Only change particles used by the block planner. Steal gains still
    use pre-theft holdings and a public finish simulation will draw once."""
    order = [s.color for s in table.seats]
    seat = next((s for s in table.seats if s.color == victim), None)
    if not seat or not seat.forecast or not seat.hand_worlds or not seat.hand_size:
        return table, 0.
    remaining = after_theft(seat.hand_worlds)
    routes = scoring_routes(board, seat)
    denied = interrupted(seat.hand_worlds, remaining, routes, seat.forecast.ratios,
                         table.bank or (19,) * 5)
    distance = (order.index(victim) - order.index(hero)) % len(order)
    # A rival acting sooner has fewer rolls to replace what we stole.
    leader = max(s.threat for s in table.seats if s.color != hero)
    urgency = 1 / (1 + .4 * (distance - 1) + .3 * (leader - seat.threat))
    seats = tuple(replace(s, hand_worlds=remaining) if s.color == victim else s
                  for s in table.seats)
    return replace(table, seats=seats), 2.5 * denied * urgency


class Candidate(Expert):
    LABEL = "Expert conditional block"

    def select_move(self, color, hand, board, actions, offered, table):
        if (actions[0].action_type != T.MOVE_ROBBER or not table.plan_blocks
                or len(table.seats) != 4 or table.target_points != 10):
            return super().select_move(color, hand, board, actions, offered, table)
        production = dict(zip(RESOURCES, production_rates(board, [s.color for s in table.seats])[color]))
        goal = LandPlan(color, hand, board, table, production).goal
        groups = defaultdict(list)
        for move in actions:
            groups[move.value[1]].append(move)
        # finish_risk models its own theft and compares all choices on the
        # same possible futures, so it must receive the original table.
        risk = finish_risk(board, color, table, actions)
        scores = {}
        for victim, choices in groups.items():
            view, urgency = conditional_block(board, color, table, victim)
            scores.update(robber_scores(board, color, view, goal, hand, choices,
                                        getattr(self, "pressure", None)))
            for move in choices:
                scores[move] += urgency - 105 * risk.get(move, 0.)
        return max(actions, key=scores.get)
