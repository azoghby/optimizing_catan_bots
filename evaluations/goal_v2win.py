"""Auction with deterministic own-turn finishes before partner pricing."""

from dataclasses import dataclass
from itertools import combinations
from typing import NamedTuple

from catanatron import Color, state_functions as sf
from catanatron.game import is_valid_action
from catanatron.models.enums import Action, ActionType as T

from bots.endgame import rates
from bots.turn_search import BUILD_COSTS, fund
from bots.v20_5 import PlanningBoard
from .goal_v2threat import army_possible as takes_army
from bots.v23 import exchange
from .goal_auction import Candidate as Auction
from .goal_opposition import bundles, history
from .hexbridge.agent import connected

ZERO = (0,) * 5
SECOND_EDGES = 96


class Line(NamedTuple):
    cost: tuple
    actions: tuple


def buildings(board, hero, need):
    """Witnesses for one or two building points. Pay for all pieces up front."""
    if need <= 0:
        yield ()
        return
    if need > 2:
        return
    houses = sorted(n for n, pair in board.buildings.items() if pair == (hero, "SETTLEMENT"))
    cities = sum(pair == (hero, "CITY") for pair in board.buildings.values())
    sites = board.buildable_node_ids(hero)

    def upgrade(node):
        return Action(hero, T.BUILD_CITY, node)

    def settle(node):
        return Action(hero, T.BUILD_SETTLEMENT, node)

    if need == 1:
        if houses and cities < 4:
            yield (upgrade(houses[0]),)
        if sites and len(houses) < 5:
            yield (settle(sites[0]),)
        return
    if len(houses) >= 2 and cities <= 2:
        yield (upgrade(houses[0]), upgrade(houses[1]))
    if sites and cities < 4:
        if houses:
            yield (upgrade(houses[0]), settle(sites[0]))
        else:
            yield (settle(sites[0]), upgrade(sites[0]))
    if len(houses) <= 3:
        for first, second in combinations(sites, 2):
            trial = board.copy()
            trial.build_settlement(hero, first)
            if second in trial.buildable_node_ids(hero):
                yield (settle(first), settle(second))
                return


def extensions(board, hero, length):
    """Every first edge, then a bounded second edge. Stop at the piece limit."""
    yield board, ()
    if length <= 0:
        return
    children = []
    for edge in sorted(board.buildable_edges(hero)):
        if connected(board, hero, edge):
            trial = board.copy()
            trial.build_road(hero, edge)
            first = (Action(hero, T.BUILD_ROAD, edge),)
            yield trial, first
            if length > 1:
                children.append((trial, first))
    budget = SECOND_EDGES
    seen = set()
    for trial, first in children:
        for edge in sorted(trial.buildable_edges(hero)):
            pair = frozenset((first[0].value, edge))
            if pair in seen or not connected(trial, hero, edge):
                continue
            if not budget:
                return
            budget -= 1
            seen.add(pair)
            branch = trial.copy()
            branch.build_road(hero, edge)
            yield branch, first + (Action(hero, T.BUILD_ROAD, edge),)


def road_budget(hands, prices, bank, can_bid):
    """Skip the expensive road tree when even its roads alone cannot be paid."""
    for n in (2, 1):
        cost = (n, n, 0, 0, 0)
        if any(fund(cost, hand, bank, prices, ZERO) for hand in hands):
            return n
        if can_bid:
            # Optimistically add two missing cards without paying the partner.
            missing = sum(max(0, x - y) for x, y in zip(cost, hands[0]))
            imports = sum(max(0, y - x) // r for x, y, r in zip(cost, hands[0], prices))
            if missing <= imports + 2:
                return n
    return 0


def lines(state, hero, gap, available, road_cap):
    """One executable witness per distinct total price, no speculative draws."""
    army = sf.player_can_play_dev(state, hero, "KNIGHT") and takes_army(state, hero)
    if army and gap <= 2:
        yield Line(ZERO, (Action(hero, T.PLAY_KNIGHT_CARD, None),))
        return
    need = gap - 2 * army
    board = PlanningBoard.snapshot(state.board)
    used = sum(owner == hero for owner in board.roads.values()) // 2
    depth = min(road_cap, 15 - used, (available - 4 * max(0, need - 2)) // 2)
    possible_award = board.road_color != hero and used + depth >= max(5, board.road_length + 1)
    if not possible_award:
        if need > 2 or available < 4 * need:
            return
        # Without the award, a road is useful only for reaching new sites.
        depth = min(depth, (available - 4 * need) // 2)
    seen = set()
    for after, roads in extensions(board, hero, depth):
        award = 2 * (board.road_color != hero and after.road_color == hero)
        remaining = need - award
        if 2 * len(roads) + max(0, remaining) * 4 > available:
            continue
        for pieces in buildings(after, hero, remaining):
            builds = roads + pieces
            cost = tuple(map(sum, zip(*(BUILD_COSTS[a.action_type] for a in builds))))
            if cost in seen or sum(cost) > available:
                continue
            seen.add(cost)
            if award + len(pieces) < gap:
                builds += (Action(hero, T.PLAY_KNIGHT_CARD, None),)
            yield Line(cost, builds)


@dataclass(frozen=True)
class Finish:
    hero: Color
    prices: tuple
    bank: tuple
    routes: tuple

    def first(self, hand):
        """Reserve the entire recipe before paying for its first action."""
        for cost, moves in self.routes:
            payment = fund(cost, hand, self.bank, self.prices, ZERO)
            if payment:
                trade = payment[2]
                return Action(self.hero, T.MARITIME_TRADE, trade) if trade else moves[0]


def winning_offer(game, actions, finish, hand, worlds, seen):
    """Only the proposal depends on observed supply. Its acceptance is uncertain."""
    asks = {}
    for world in worlds:
        supply = set()
        for c, cards in world.items():
            if c != finish.hero:
                for amount in (1, 2):
                    supply.update(bundles(cards, amount))
        for ask in supply:
            asks[ask] = asks.get(ask, 0) + 1
    for giving, taking in ((1, 1), (2, 1), (2, 2), (1, 2)):
        if sum(hand) + taking - giving < min(sum(line.cost) for line in finish.routes):
            continue
        for ask in sorted(asks, key=lambda a: (-asks[a], a)):
            if sum(ask) != taking or 2 * asks[ask] < len(worlds):
                continue
            for pay in bundles(hand, giving):
                if pay + ask in seen or any(a and b for a, b in zip(pay, ask)):
                    continue
                if finish.first(exchange(hand, pay, ask)):
                    offer = Action(finish.hero, T.OFFER_TRADE, pay + ask)
                    if is_valid_action(actions, game.state, offer):
                        return offer


def secure(bot, game, actions):
    s, hero = game.state, bot.color
    if (game.vps_to_win != 10 or len(s.colors) != 4 or s.is_initial_build_phase
            or s.current_color() != hero or s.colors[s.current_turn_index] != hero
            or s.is_road_building):
        return
    gap = game.vps_to_win - sf.get_actual_victory_points(s, hero)
    if not 1 <= gap <= 4:
        return
    kinds = {a.action_type for a in actions}
    if T.ROLL in kinds and gap <= 2 and takes_army(s, hero):
        return next((a for a in actions if a.action_type == T.PLAY_KNIGHT_CARD), None)
    if T.END_TURN not in kinds and T.CONFIRM_TRADE not in kinds:
        return

    hand = tuple(sf.get_player_freqdeck(s, hero))
    confirms = [(a, exchange(hand, a.value[:5], a.value[5:10])) for a in actions
                if a.action_type == T.CONFIRM_TRADE]
    seen = history(s, hero)
    memory = getattr(bot, "_observed", None)
    offer_cap = min(2, bot.limit) if bot.limit is not None else 2
    can_bid = (T.END_TURN in kinds and len(seen) < offer_cap
               and memory and memory.matches(game) and memory.index == len(s.action_records)
               and not kinds.intersection((T.PLAY_MONOPOLY, T.PLAY_YEAR_OF_PLENTY, T.PLAY_ROAD_BUILDING)))
    available = max([sum(hand) + int(bool(can_bid))] + [sum(h) for _, h in confirms])
    prices, bank = rates(s.board, hero), tuple(s.resource_freqdeck)
    hands = [hand] + [h for _, h in confirms]
    road_cap = road_budget(hands, prices, bank, can_bid)
    routes = tuple(lines(s, hero, gap, available, road_cap))
    if not routes:
        return
    finish = Finish(hero, prices, bank, routes)
    direct = finish.first(hand)
    if direct:
        if T.CANCEL_TRADE in kinds:
            return next(a for a in actions if a.action_type == T.CANCEL_TRADE)
        return direct if direct in actions else None
    for move, received in confirms:
        if min(received) >= 0 and finish.first(received):
            return move
    if can_bid:
        return winning_offer(game, actions, finish, hand, memory.worlds, seen)


class Candidate(Auction):
    LABEL = "Auction proven finish"

    def decide(self, game, playable_actions):
        self.last_search = None
        return secure(self, game, playable_actions) or super().decide(game, playable_actions)
