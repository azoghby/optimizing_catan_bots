"""Opt-in V21 policies. Observations are public except for the acting hand."""

from dataclasses import dataclass, field, replace
from functools import lru_cache
from itertools import product
from math import comb, prod
from random import Random
from time import monotonic

from catanatron.apply_action import yield_resources
from catanatron.models.enums import ActionType as T
from catanatron.state_functions import get_actual_victory_points, get_dev_cards_in_hand

from experiments.midgame_world import sampled_game

from .army_draw import point_draw_chance
from .endgame import capture_distance, rates, road_finish_chance
from .land_strategy import CITY, DEVELOPMENT, SETTLEMENT, LandPlan
from .opponent import History
from .practice import TrialNormal, tactical_rollout
from .trade_policy import TradeTable
from .turn_search import fund
from .v20 import candidates, search, select
from .v20_5 import PlanningBoard

CARDS = ("KNIGHT", "VICTORY_POINT", "ROAD_BUILDING", "MONOPOLY", "YEAR_OF_PLENTY")


@dataclass(frozen=True)
class Profile:
    style: str
    demand: tuple
    weights: tuple
    chances: tuple
    distance: int | None
    successive_awards: float


@lru_cache(maxsize=2048)
def allocations(pool, held, gap):
    """Feasible hands with combinatorial weights, excluding already-won hands."""
    limits = [range(min(held, n) + 1) for n in pool]
    return tuple(
        (hand, prod(comb(n, k) for n, k in zip(pool, hand)))
        for hand in product(*limits)
        if sum(hand) == held and hand[1] < gap
    )


@lru_cache(maxsize=4096)
def belief(pool, held, gap, weights):
    rows = [
        (hand, mass * prod(w for w, k in zip(weights, hand) if k))
        for hand, mass in allocations(pool, held, gap)
    ]
    total = sum(mass for _, mass in rows)
    chances = tuple(
        sum(mass for hand, mass in rows if hand[i]) / total if total else 0.0
        for i in range(5)
    )
    # The same hand must contain both cards. Never multiply their marginals.
    together = sum(mass for hand, mass in rows if hand[0] and hand[2])
    return chances, together / total if total else 0.0


@dataclass
class Evidence:
    history: History = field(default_factory=History)
    age: int = 0
    ports: float = 0.0
    offer: tuple = ()
    route_key: tuple = ()
    distance: int | None = None

    def observe(self, a):
        kind = a.action_type
        self.history.observe(
            kind.name, a.value if kind in (T.OFFER_TRADE, T.CONFIRM_TRADE) else None
        )
        if kind == T.END_TURN:
            self.ports *= 0.8
            self.age += 1
            self.offer = ()
        elif kind == T.MARITIME_TRADE and sum(bool(x) for x in a.value[:-1]) < 4:
            self.ports += 1
        elif kind == T.OFFER_TRADE:
            self.offer = a.value
        elif kind == T.BUY_DEVELOPMENT_CARD or kind.name.startswith("PLAY_"):
            self.age = 0


class Journal:
    def __init__(self, game):
        self.key = (game.id, id(game.state.action_records))
        self.seats = {c: Evidence() for c in game.state.colors}
        self.started = False
        self.index = 0
        self.last = None

    def matches(self, game):
        records = game.state.action_records
        return (
            self.key == (game.id, id(records))
            and self.index <= len(records)
            and (not self.index or id(records[self.index - 1]) == self.last)
        )

    def update(self, records):
        for record in records[self.index :]:
            self.started |= record.action.action_type == T.ROLL
            if self.started:
                self.seats[record.action.color].observe(record.action)
        self.index = len(records)
        self.last = id(records[-1]) if records else None


def profile(evidence, board, seat, table):
    history, age = evidence.history, evidence.age
    ports, offer = evidence.ports, evidence.offer
    style = "port" if ports >= 1.5 else history.style
    distance = None
    if not seat.has_road and seat.points >= table.target_points - 4:
        # Reuse route geometry across offers, draws and rolls. A new
        # building can cut a route without changing the road count.
        key = (
            frozenset(board.roads.items()),
            frozenset(board.buildings.items()),
            board.road_color,
            board.road_length,
        )
        if key != evidence.route_key:
            evidence.distance = capture_distance(
                PlanningBoard.snapshot(board), seat.color, 3
            )
            evidence.route_key = key
        distance = evidence.distance
    # Bounded likelihood ratios, not learned probabilities. A generous bid
    # is evidence only when the seller could already use a comparable port.
    trap = False
    if offer and table.turn_color == seat.color and table.playable_hidden:
        prices = rates(board, seat.color)
        trap = any(
            n >= 3 and n >= prices[i] * sum(offer[5:10])
            for i, n in enumerate(offer[:5])
        )
    weights = (
        seat.knight_odds,
        1 + 0.08 * min(age, 5),
        1.4 if distance and distance <= 2 else 1.0,
        1.8 if trap else 1.0,
        1.15 if sum(history.demand) >= 2 else 1.0,
    )
    probs, together = belief(
        table.unseen_development,
        seat.dev_count,
        table.target_points - seat.points,
        weights,
    )
    army_target = max([3] + [s.knights + 1 for s in table.seats if s.has_army])
    if not distance or seat.has_army or seat.knights + 1 < army_target:
        together = 0.0
    return Profile(style, tuple(history.demand), weights, probs, distance, together)


@dataclass(frozen=True)
class IntentTable(TradeTable):
    profiles: tuple = ()

    def trade_risk(self, partner, gets, pays):
        risk = super().trade_risk(partner, gets, pays)
        info = dict(self.profiles).get(partner)
        if not info:
            return risk
        # Increase the price of helping a rival's demonstrated plan, while
        # preserving the base policy's own winning trade and counter checks.
        support = {
            "road": sum(gets[:2]),
            "development": sum(gets[2:]),
            "hybrid": 0.5 * sum(gets),
            "port": max(gets),
        }.get(info.style, 0.0)
        demand = sum(min(x, y) for x, y in zip(gets, info.demand))
        return risk + self.leader_pressure(partner) * (0.16 * support + 0.1 * demand)


def site_denial(board, node, rival, style):
    """Value the loss of the rival's best accessible production after our build."""
    if style == "uncertain":
        return 0.0
    sites = board.buildable_node_ids(rival)
    blocked = {node, *board.buildable_subgraph[node]}
    if not blocked.intersection(sites):
        return 0.0
    favorite = {
        "road": ("WOOD", "BRICK"),
        "development": ("WHEAT", "ORE", "SHEEP"),
    }.get(style, ())
    owned = board.get_player_port_resources(rival) if style == "port" else set()

    def value(n):
        income = sum(
            rate * (1.5 if resource in favorite else 1.0)
            for resource, rate in board.map.node_production[n].items()
        )
        if style == "port" and any(
            n in nodes and resource not in owned
            for resource, nodes in board.map.port_nodes.items()
        ):
            income += 0.10
        return income

    removed = max(value(n) for n in sites if n in blocked)
    fallback = max((value(n) for n in sites if n not in blocked), default=0.0)
    return min(0.06, 0.15 * max(0.0, removed - fallback))


class IntentPlan(LandPlan):
    def adjust_purchases(self, cards):
        """Retain the standard development purchase scores."""

    def building_gain(self, kind, node):
        gain = super().building_gain(kind, node)
        if kind != T.BUILD_SETTLEMENT or self.initial or self.defensive_sites.get(node):
            return gain
        return gain + max(
            (site_denial(self.board, node, c, p.style) for c, p in self.table.profiles),
            default=0.0,
        )


def immediate(game, actions):
    """Only deterministic builds, never inspect a card draw or a dice result."""
    color = game.state.current_color()
    gap = game.vps_to_win - get_actual_victory_points(game.state, color)
    if gap > 3:
        return None
    for a in actions:
        if a.action_type not in (T.BUILD_ROAD, T.BUILD_CITY, T.BUILD_SETTLEMENT):
            continue
        if a.action_type == T.BUILD_ROAD and (
            gap > 2 or game.state.board.road_color == color
        ):
            continue
        branch = game.copy()
        branch.execute(a)
        if get_actual_victory_points(branch.state, color) >= game.vps_to_win:
            return a


def finish_reserve(color, hand, board, table, payment):
    """Next-roll winning chances lost by spending on defense, before new sites."""
    if table.own_points != table.target_points - 1:
        return 0.0
    houses = sum(v == (color, "SETTLEMENT") for v in board.buildings.values())
    cities = sum(v == (color, "CITY") for v in board.buildings.values())
    costs = []
    if houses and cities < 4:
        costs.append(CITY)
    if houses < 5 and board.buildable_node_ids(color):
        costs.append(SETTLEMENT)
    draw = point_draw_chance(table, color, table.unseen_development)
    prices = rates(board, color)

    def score(cards, bank, roll):
        paid = yield_resources(board, bank, roll)[0] if roll != 7 else {}
        h = tuple(x + y for x, y in zip(cards, paid.get(color, (0,) * 5)))
        stock = tuple(n - sum(p[i] for p in paid.values()) for i, n in enumerate(bank))
        if any(fund(cost, h, stock, prices, (0,) * 5) for cost in costs):
            return 1.0
        return draw if draw and fund(DEVELOPMENT, h, stock, prices, (0,) * 5) else 0.0

    loss = 0.0
    for roll in range(2, 13):
        if roll == 7 and sum(hand) > table.discard_limit:
            continue
        loss += (6 - abs(roll - 7)) * (
            score(hand, table.bank, roll) - score(payment[0], payment[1], roll)
        )
    return max(0.0, loss / 36)


class V21(TrialNormal):
    LABEL = "V21 experimental"
    reserve = staticmethod(finish_reserve)

    def decide(self, game, playable_actions):
        self.profiles = {}
        if not hasattr(self, "journal") or not self.journal.matches(game):
            self.journal = Journal(game)
        self.journal.update(game.state.action_records)
        return immediate(game, playable_actions) or super().decide(
            game, playable_actions
        )

    def select_move(self, color, hand, board, actions, offered, table):
        kinds = {a.action_type for a in actions}
        compare_sites = (
            not table.initial
            and sum(a.action_type == T.BUILD_SETTLEMENT for a in actions) > 1
        )
        if (
            compare_sites
            or kinds & {T.REJECT_TRADE, T.CONFIRM_TRADE, T.MOVE_ROBBER}
            or (
                T.END_TURN in kinds
                and any(
                    s.points >= table.target_points - 4
                    for s in table.seats
                    if s.color != color
                )
            )
        ):
            seats = []
            original = self.pressure
            if original:
                self.pressure = original.copy()
            for s in table.seats:
                if s.color == color:
                    seats.append(s)
                    continue
                info = profile(self.journal.seats[s.color], board, s, table)
                self.profiles[s.color] = info
                knight, vp, roads, monopoly, plenty = info.chances
                # Allow the Knight and Road Building on successive turns only.
                pressure = 0.15 * vp + 0.08 * plenty + 0.10 * monopoly
                if info.distance:
                    pressure += (
                        0.25 * roads
                        + 0.45 * road_finish_chance(s, table)
                        + 0.45 * info.successive_awards
                    )
                if s.knights >= 2 and not s.has_army:
                    pressure += 0.15 * knight
                seats.append(replace(s, race_bonus=s.race_bonus + pressure))
                if self.pressure:
                    self.pressure[s.color] *= 1 + pressure
            table = IntentTable(
                **vars(
                    replace(
                        table,
                        seats=tuple(seats),
                        plan_type=IntentPlan if compare_sites else table.plan_type,
                    )
                ),
                profiles=tuple(self.profiles.items()),
            )
            try:
                return super().select_move(color, hand, board, actions, offered, table)
            finally:
                self.pressure = original
        return super().select_move(color, hand, board, actions, offered, table)


def sampler(profiles):
    """Importance-resample complete worlds, keeping the shared deck consistent."""

    def draw(game, seed):
        if not any(any(p.chances) for p in profiles.values()):
            return sampled_game(game, seed)
        worlds = [sampled_game(game, seed + i * 1000003) for i in range(3)]

        def weight(g):
            return prod(
                w
                for c, p in profiles.items()
                for name, w in zip(CARDS, p.weights)
                if get_dev_cards_in_hand(g.state, c, name)
            )

        return Random(seed ^ 0x21).choices(worlds, weights=list(map(weight, worlds)))[0]

    return draw


def late_choices(game, base):
    s = game.state
    if (
        s.is_resolving_trade
        or s.is_initial_build_phase
        or len(s.colors) != 4
        or not any(a.action_type == T.END_TURN for a in game.playable_actions)
        or base.action_type
        not in (T.END_TURN, T.BUY_DEVELOPMENT_CARD, T.OFFER_TRADE, T.BUILD_ROAD)
    ):
        return []
    for record in reversed(s.action_records):
        if record.action.action_type == T.ROLL:
            break
        if record.action.color == base.color:
            return []
    choices = [base]
    for kind in (T.BUILD_CITY, T.BUILD_SETTLEMENT, T.BUY_DEVELOPMENT_CARD):
        moves = [a for a in game.playable_actions if a.action_type == kind]
        if moves and base.action_type != kind:
            choices.append(
                max(
                    moves,
                    key=lambda a: (
                        sum(s.board.map.node_production[a.value].values())
                        if kind != T.BUY_DEVELOPMENT_CARD
                        else 0
                    ),
                )
            )
    return [(a, None) for a in choices[:3]]


def rollout(game, tree, path, rng):
    # Sampled opponents can defend and counter, without nested Expert searches.
    if not isinstance(game.state.current_player(), V21):
        game.state.players = [V21(c) for c in game.state.colors]
    return tactical_rollout(game, tree, path, rng)


class V21Expert(V21):
    LABEL = "V21 Expert experimental"
    budget = 1.5
    worlds = 10
    rounds = 3

    def decide(self, game, playable_actions):
        deadline = monotonic() + self.budget
        self.last_search = None
        base = super().decide(game, playable_actions)
        points = get_actual_victory_points(game.state, self.color)
        if points >= game.vps_to_win - 3:
            if immediate(game, [base]):
                return base
            choices = late_choices(game, base)
        else:
            choices = [
                p
                for p in candidates(game, base)
                if p[0] == base or p[0].action_type != T.OFFER_TRADE
            ]
        if len(choices) < 2 or monotonic() >= deadline:
            return base
        samples = search(
            game,
            choices,
            self.worlds,
            self.rounds,
            deadline,
            rollout=rollout,
            sample=sampler(self.profiles),
        )
        best = select(samples)
        self.last_search = len(samples[0]), best
        return choices[best][0]
