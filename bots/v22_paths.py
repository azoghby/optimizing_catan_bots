"""Seat-visible, backward victory plans. Time is measured in own turns.

The alternatives are resource budgets, not forced move sequences. Assume
stationary production, available bank stock, and no help from other players.
Use legal board geometry for new sites and awards. Replan after every change.
"""

from collections import Counter, deque
from dataclasses import dataclass
from functools import lru_cache
from math import comb

from catanatron.models.enums import RESOURCES
from catanatron.models.enums import ActionType as T
from catanatron.state_functions import (
    get_actual_victory_points,
    get_dev_cards_in_hand,
    get_largest_army,
    get_played_dev_cards,
    get_player_freqdeck,
    get_visible_victory_points,
    player_can_play_dev,
)

from .endgame import rates
from .land_strategy import CITY, DEVELOPMENT, ROAD, SETTLEMENT
from .player import unseen_development
from .turn_search import fund
from .v20_5 import PlanningBoard


@dataclass(frozen=True)
class Path:
    style: str
    cities: int
    settlements: int
    road: bool
    army: bool
    hidden: int
    roads: int
    knights: int
    draws: int
    cost: tuple
    turns: float
    probability: float  # Chance the projected draws supply the required cards.
    score: float  # Lower is better. Includes delay, uncertainty and competition.
    edges: tuple
    sites: tuple
    road_card: bool


@dataclass(frozen=True)
class Plan:
    style: str
    paths: tuple
    turns: float
    hand: tuple
    prices: tuple

    def bonus(self, action):
        """Small VP preferences. The tactical policy owns legality and wins."""
        if not self.paths:
            return 0.0
        p = self.paths[0]
        kind, value = action.action_type, action.value
        if kind == T.BUILD_CITY:
            return 0.18 if p.cities else 0.0
        if kind == T.BUILD_SETTLEMENT:
            return 0.18 if value in p.sites else 0.06 if p.settlements else 0.0
        if kind == T.BUILD_ROAD:
            return 0.18 if tuple(sorted(value)) in p.edges else 0.0
        if kind == T.BUY_DEVELOPMENT_CARD:
            return 0.14 * p.probability if p.draws else 0.0
        if kind == T.PLAY_KNIGHT_CARD:
            return 0.14 if p.army else 0.0
        if kind == T.PLAY_ROAD_BUILDING:
            return 0.14 if p.road_card else 0.0
        if kind == T.MARITIME_TRADE:
            change = tuple(int(value[-1] == r) - value[:-1].count(r) for r in RESOURCES)
        elif kind in (T.OFFER_TRADE, T.CONFIRM_TRADE, T.ACCEPT_TRADE, T.COUNTER_TRADE):
            sign = -1 if kind in (T.ACCEPT_TRADE, T.COUNTER_TRADE) else 1
            change = tuple(sign * (b - a) for a, b in zip(value[:5], value[5:10]))
        else:
            return 0.0

        def shortage(cards):
            missing = sum(max(0, n - h) for n, h in zip(p.cost, cards))
            imports = sum(
                max(0, h - n) // price
                for h, n, price in zip(cards, p.cost, self.prices)
            )
            return max(0, missing - imports)

        after = tuple(h + x for h, x in zip(self.hand, change))
        return max(-0.30, min(0.30, 0.12 * (shortage(self.hand) - shortage(after))))


@lru_cache(maxsize=4096)
def _draws(pool, left, knights, points):
    """Median joint draw budget without replacement, capped by public deck size.

    Opponent hands are exchangeable with unseen deck slots. A held Knight
    can never double as a VP. A scarce remaining deck may not reach 50%.
    """
    if not knights and not points:
        return 0, 1.0
    k, v = pool[:2]
    total = sum(pool)
    if k < knights or v < points or left < knights + points:
        return None
    for n in range(knights + points, left + 1):
        mass = sum(
            comb(k, i) * comb(v, j) * comb(total - k - v, n - i - j)
            for i in range(knights, min(k, n - points) + 1)
            for j in range(points, min(v, n - i) + 1)
        )
        prob = mass / comb(total, n)
        if prob >= 0.5 or n == left:
            return n, prob


def _catalog(board, color, available):
    """Find reachable settlement sequences without crossing rival buildings.

    Each prefix is feasible. Greedy shortest-first selection may miss better
    combinations, but adjacent sites and shared road segments never count twice.
    """
    frontier = deque(
        (n, ()) for n in sorted(set().union(*board.find_connected_components(color)))
    )
    seen = {n for n, _ in frontier}
    sites, edges = (), ()
    out = [(sites, edges)]
    allowed = board.board_buildable_ids.copy()
    while frontier and len(sites) < 5:
        node, route = frontier.popleft()
        if node in allowed:
            additions = tuple(e for e in route if e not in edges)
            if len(edges) + len(additions) <= available:
                sites += (node,)
                edges += additions
                out.append((sites, edges))
                allowed.difference_update((node, *board.buildable_subgraph[node]))
        if len(route) >= min(available, 4):
            continue
        for nxt in sorted(board.buildable_subgraph[node]):
            edge = tuple(sorted((node, nxt)))
            if (
                nxt not in seen
                and edge not in board.roads
                and not board.is_enemy_node(nxt, color)
            ):
                seen.add(nxt)
                frontier.append((nxt, route + (edge,)))
    return out


def _road_line(board, color, remaining):
    """A bounded constructive estimate. Only credit verified captures."""
    if board.road_color == color:
        return None
    target = max(5, board.road_length + 1)
    limit = min(remaining, 5)
    if 15 - remaining + limit < target:
        return None
    # Prefer connected extensions or bridges to disconnected fragments.
    path = ()
    for _ in range(limit):
        best = None
        for edge in sorted(board.buildable_edges(color)):
            trial = board.copy()
            trial.build_road(color, edge)
            if trial.road_color == color:
                return trial, path + (edge,)
            if best is None or trial.road_lengths[color] > best[0]:
                best = (trial.road_lengths[color], edge, trial)
        if not best:
            break
        _, edge, board = best
        path += (edge,)
    return None


def _geometry(board, color):
    b = PlanningBoard.snapshot(board)
    remaining = 15 - sum(c == color for c in b.roads.values()) // 2
    routes = {False: _catalog(b, color, remaining)}
    capture = _road_line(b, color, remaining)
    if capture:
        after, edges = capture
        routes[True] = [
            (sites, edges + more)
            for sites, more in _catalog(after, color, remaining - len(edges))
        ]
    return routes


def _turns(cost, hand, income, prices, bank):
    # Solve the piecewise linear break-even time where production plus port
    # exports covers all deficits. Round only the current surplus at t=0.
    if sum(max(0, c - h) for c, h in zip(cost, hand)) <= sum(
        max(0, h - c) // r for c, h, r in zip(cost, hand, prices)
    ):
        return 0.0 if fund(cost, hand, bank, prices, (0,) * 5) else 1.0
    balance = slope = 0.0
    bends = []
    for n, h, p, r in zip(cost, hand, income, prices):
        if n > h:
            balance -= n - h
            slope += p
            if p:
                bends.append(((n - h) / p, p * (1 - 1 / r)))
        else:
            balance += (h - n) / r
            slope += p / r
    for t, change in sorted(bends):
        if balance + slope * t >= 0:
            break
        balance += change * t
        slope -= change
    return max(1.0, -balance / max(0.001, slope))


def _commitment(records, color):
    """Decayed investment history survives reloads and is independent of queries."""
    weights = Counter()
    age = 0
    for record in reversed(records):
        a = record.action
        if a.color != color:
            continue
        if a.action_type == T.END_TURN:
            age += 1
            if age > 6:
                break
        elif a.action_type == T.MARITIME_TRADE:
            if a.value[2] is None or a.value[3] is None:
                weights["port"] += 0.75**age
        else:
            style = {
                T.BUILD_ROAD: "road",
                T.BUILD_CITY: "development",
                T.BUY_DEVELOPMENT_CARD: "development",
                T.BUILD_SETTLEMENT: "expansion",
            }.get(a.action_type)
            if style:
                weights[style] += 0.75**age
    return weights


class Planner:
    """Reuse geometry across rolls and exchanges. All other signals are live."""

    def __init__(self):
        self.key = None

    def update(self, game, color):
        s = game.state
        board = s.board
        gap = game.vps_to_win - get_actual_victory_points(s, color)
        hand = tuple(get_player_freqdeck(s, color))
        prices = rates(board, color)
        if gap <= 0 or s.is_initial_build_phase:
            return Plan("hybrid", (), 0.0 if gap <= 0 else float("inf"), hand, prices)
        key = (
            board.map,
            color,
            frozenset(board.roads.items()),
            frozenset(board.buildings.items()),
            board.road_color,
            board.road_length,
        )
        if key != self.key:
            self.routes = _geometry(board, color)
            self.key = key
        houses = cities = 0
        income = [0.0] * 5
        for node, (owner, kind) in board.buildings.items():
            if owner != color:
                continue
            houses += kind == "SETTLEMENT"
            cities += kind == "CITY"
            for tile in board.map.adjacent_tiles[node]:
                if tile.resource:
                    # A robber usually moves before a long plan is complete.
                    discount = (
                        0.35
                        if tile is board.map.land_tiles[board.robber_coordinate]
                        else 1.0
                    )
                    income[RESOURCES.index(tile.resource)] += (
                        (6 - abs(7 - tile.number))
                        / 36
                        * (1 + (kind == "CITY"))
                        * len(s.colors)
                        * discount
                    )
        holder, size = get_largest_army(s)
        played = get_played_dev_cards(s, color, "KNIGHT")
        needed = max(1, (size + 1 if holder else 3) - played)
        held = get_dev_cards_in_hand(s, color, "KNIGHT")
        pool = unseen_development(s, color)
        left = len(s.development_listdeck)
        prior = _commitment(s.action_records, color)
        rivals = [c for c in s.colors if c != color]
        contested = set().union(*(board.buildable_node_ids(c) for c in rivals))
        lead = max((get_visible_victory_points(s, c) for c in rivals), default=0)
        knight_race = max(
            (get_played_dev_cards(s, c, "KNIGHT") for c in rivals), default=0
        )
        paths = []
        for road, choices in self.routes.items():
            for army in (False, True):
                if army and (holder == color or needed > held + min(left, pool[0])):
                    continue
                remaining = gap - 2 * (road + army)
                if remaining < -1:
                    continue
                knights = needed if army else 0
                for sites, edges in choices:
                    settlements = len(sites)
                    if settlements > max(0, remaining):
                        break
                    for upgrades in range(
                        min(
                            4 - cities,
                            houses + settlements,
                            max(0, remaining - settlements),
                        )
                        + 1
                    ):
                        if not 0 <= houses + settlements - upgrades <= 5:
                            continue
                        hidden = max(0, remaining - settlements - upgrades)
                        draw = _draws(pool, left, max(0, knights - held), hidden)
                        if not draw:
                            continue
                        draws, prob = draw
                        roads = len(edges)
                        free = min(
                            roads,
                            s.free_roads_available if s.current_color() == color else 0,
                        )
                        use_card = (
                            roads - free > 0
                            and get_dev_cards_in_hand(s, color, "ROAD_BUILDING") > 0
                        )
                        # A free road is not free if it consumes the only card
                        # play needed for a winning Knight this turn.
                        options = (True, False) if use_card else (False,)
                        budgets = []
                        for card in options:
                            paid = max(0, roads - free - 2 * card)
                            cost = tuple(
                                c * upgrades + h * settlements + r * paid + d * draws
                                for c, h, r, d in zip(
                                    CITY, SETTLEMENT, ROAD, DEVELOPMENT
                                )
                            )
                            plays = knights + int(card)
                            can_play = (
                                knights and player_can_play_dev(s, color, "KNIGHT")
                            ) or (
                                card and player_can_play_dev(s, color, "ROAD_BUILDING")
                            )
                            turns = max(
                                _turns(cost, hand, income, prices, s.resource_freqdeck),
                                plays - int(bool(can_play)),
                            )
                            budgets.append((turns, cost, card))
                        turns, cost, use_card = min(budgets, key=lambda item: item[0])
                        # Drawn Knights become playable on a later turn.
                        if knights > held:
                            turns = max(turns, 1.0)
                        style = (
                            "hybrid"
                            if road and army
                            else "road"
                            if road
                            else "development"
                            if army or upgrades + hidden > settlements
                            else "expansion"
                            if settlements
                            else "hybrid"
                        )
                        if turns and any(
                            p == 2 and h + t * turns - n >= 2
                            for h, t, n, p in zip(hand, income, cost, prices)
                        ):
                            style = "port"
                        risk = 0.35 * sum(n in contested for n in sites)
                        risk += (
                            0.35 if knight_race >= played else 0.1
                        ) * army + 0.12 * roads
                        risk += (1 - prob) * (1 + turns * 0.35)
                        # A real immediate route must always beat a speculative one.
                        score = turns + risk - min(0.6, 0.15 * prior[style])
                        if not turns and not draws:
                            score = -1.0 + risk * 0.1
                        if lead >= game.vps_to_win - 2:
                            score += 0.4 * (1 - prob)
                        paths.append(
                            Path(
                                style,
                                upgrades,
                                settlements,
                                road,
                                army,
                                hidden,
                                roads,
                                knights,
                                draws,
                                cost,
                                turns,
                                prob,
                                score,
                                edges,
                                sites,
                                use_card,
                            )
                        )
        paths.sort(key=lambda p: p.score)
        if not paths:
            return Plan("hybrid", (), float("inf"), hand, prices)
        best = paths[0]
        return Plan(best.style, tuple(paths), best.turns, hand, prices)
