"""Opt-in purchase policy comparing alternative paths to ten with public evidence."""
from dataclasses import dataclass
from functools import lru_cache
from math import comb, log

from catanatron.models.enums import ActionType as T, RESOURCES
from .bot import choose
from .card_memory import COST
from .intelligence import BuildForecast, finish_features, finish_probability, production_rates
from .land_strategy import LandPlan
from .player import BotPlayer as Incumbent


@dataclass(frozen=True)
class Route:
    cities: int
    settlements: int
    roads: int
    draws: int
    knights: int
    points_from_cards: int
    rolls: float
    chance: float
    score: float


@lru_cache(maxsize=4096)
def draw_odds(pool, draws, knights, points):
    """Joint hypergeometric estimate, without reading opponents' cards or deck order."""
    k, vp, *rest = pool
    if draws > sum(pool) or knights > k or points > vp or knights + points > draws:
        return 0.
    ways = sum(comb(k, i) * comb(vp, j) * comb(sum(rest), draws - i - j)
               for i in range(knights, min(k, draws) + 1)
               for j in range(points, min(vp, draws - i) + 1))
    return ways / comb(sum(pool), draws)


def pressure(table, color):
    seats = table.seats
    start = next(i for i, s in enumerate(seats) if s.color == color)
    target = next((s.knights + 1 for s in seats if s.has_army), 3)
    survival = 1.
    for distance in range(1, len(seats)):
        seat = seats[(start + distance) % len(seats)]
        if seat.forecast:
            survival *= 1 - finish_probability(finish_features(seat, target, distance))
    return 1 - survival


def project(board, action):
    trial = board.copy()
    if action.action_type == T.BUILD_CITY:
        trial.build_city(action.color, action.value)
    elif action.action_type == T.BUILD_SETTLEMENT:
        trial.build_settlement(action.color, action.value)
    elif action.action_type == T.BUILD_ROAD:
        trial.build_road(action.color, action.value)
    return trial


def plans(board, action, hand, table, urgency):
    """Estimate finish costs on the projected board. A route is not a forced sequence."""
    actor = action.color
    trial = project(board, action)
    left = tuple(h - n for h, n in zip(hand, COST[action.action_type]))
    rates = production_rates(trial, [s.color for s in table.seats])[actor]
    land = LandPlan(actor, left, trial, table, dict(zip(RESOURCES, rates)))
    ratios = tuple(2 if r in land.ports else 3 if None in land.ports else 4 for r in RESOURCES)
    forecast = BuildForecast((), tuple(rates), ratios, left)
    seat = next(s for s in table.seats if s.color == actor)
    points = table.own_points + int(action.action_type in (T.BUILD_CITY, T.BUILD_SETTLEMENT))
    if trial.road_color == actor and board.road_color != actor:
        points += 2
    need = table.target_points - points
    bought = int(action.action_type == T.BUY_DEVELOPMENT_CARD)
    pool = table.unseen_development
    deck = sum(pool) - sum(s.dev_count for s in table.seats if s.color != actor)
    army = next((s.knights + 1 for s in table.seats if s.has_army), 3)
    plays = max(1, army - seat.knights)
    available = [0]
    if not seat.has_army and plays <= table.own_knights_in_hand + 2:
        available.append(plays)
    award = land.award_line
    # Re-evaluate open sites after a road capture. Never count a site and its neighbour.
    for claim in (False, True) if award else (False,):
        future = award[1] if claim else trial
        roads = award[0][0] if claim else 0
        sites = set(future.buildable_node_ids(actor))
        two = any(b not in future.buildable_subgraph[a] for a in sites for b in sites if a != b)
        capacity = 2 if two else int(bool(sites))
        for play in available:
            required = max(0, play - table.own_knights_in_hand)
            gap = need - 2 * (claim + bool(play))
            for houses in range(capacity + 1):
                for cities in range(min(4 - land.cities, land.settlements + houses) + 1):
                    if houses > 5 - land.settlements + cities:
                        continue
                    vp = max(0, gap - houses - cities)
                    if vp > 2 or (houses + cities > max(0, gap)):
                        continue
                    for draws in range(max(bought, required + vp), min(4, deck) + 1):
                        chance = draw_odds(pool, draws, required, vp)
                        if chance < .08:
                            continue
                        new = draws - bought
                        cost = (roads + houses, roads + houses, houses + new,
                                houses + 2 * cities + new, 3 * cities + new)
                        rolls = max(forecast.delay(left, cost), 4 * play)
                        # Delayed awards and contested sites may disappear while saving.
                        exposure = min(1., rolls / 4)
                        if claim:
                            chance *= 1 - exposure * (.12 + .45 * land.road_retake(future))
                        if houses and not (sites - land.rival_sites):
                            chance *= 1 - .4 * exposure
                        score = rolls * (1 + 2 * urgency) - 8 * log(chance)
                        yield Route(cities, houses, roads, draws, play, vp, rolls, chance, score)
                        if chance == 1 or (not required and not vp):
                            break


def compare(color, hand, board, actions, table, baseline):
    if (baseline.action_type not in COST or table.target_points != 10 or len(table.seats) != 4
            or not 4 <= table.own_points <= 7 or table.free_roads or table.initial
            or not any(a.action_type == T.END_TURN for a in actions)):
        return {}
    kinds = {a.action_type for a in actions} & set(COST)
    if len(kinds) < 2:
        return {}
    if baseline.action_type == T.BUILD_ROAD and table.own_points == 7:
        return {}
    choices = [baseline]
    for kind in (T.BUILD_SETTLEMENT, T.BUILD_CITY, T.BUY_DEVELOPMENT_CARD):
        if kind in kinds and kind != baseline.action_type:
            possible = [a for a in actions if a.action_type == kind]
            if kind == T.BUY_DEVELOPMENT_CARD:
                choices.append(possible[0])
            else:
                choices.append(max(possible, key=lambda a: sum(board.map.node_production[a.value].values())))
    if len(choices) == 1:
        return {}
    urgency = pressure(table, color)
    result = {}
    for action in choices:
        route = min(plans(board, action, hand, table, urgency), key=lambda r: r.score, default=None)
        if route:
            result[action] = route
    return result


class BotPlayer(Incumbent):
    LABEL = "route experiment"

    @staticmethod
    def select_move(color, hand, board, actions, offered, table):
        baseline = choose(color, hand, board, actions, offered, table)
        routes = compare(color, hand, board, actions, table, baseline)
        if baseline not in routes:
            return baseline
        best = min(routes, key=lambda a: routes[a].score)
        return best if routes[best].score + 3 < routes[baseline].score else baseline
