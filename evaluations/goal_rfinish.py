"""Research-only Sites successor for funded turns and preserving closing hands."""

from functools import lru_cache
from itertools import combinations_with_replacement
from typing import NamedTuple

import numpy as np
from catanatron import state_functions as sf
from catanatron.models.enums import Action, ActionType as T, RESOURCES

from bots.endgame import rates
from bots.land_strategy import SETTLEMENT
from bots.production_forecast import RoundForecast
from bots.turn_search import BUILD_COSTS, fund, payments
from bots.v20_5 import PlanningBoard
from bots.v23 import exchange
from .goal_v2sites import Candidate as Sites
from .goal_v2threat import army_possible
from .goal_v2win import ZERO, buildings, lines
from .hexbridge.agent import connected


class Supply(NamedTuple):
    hand: tuple
    bank: tuple
    draw: object
    free: int


def supplies(state, hero, hand, bank, rolled):
    """One development play. Only public aggregate supply enters Monopoly."""
    if state.is_road_building:
        yield Supply(hand, bank, None, state.free_roads_available)
        return
    if rolled:
        yield Supply(hand, bank, None, 0)
    if sf.player_can_play_dev(state, hero, "ROAD_BUILDING"):
        yield Supply(hand, bank, Action(hero, T.PLAY_ROAD_BUILDING, None), 2)
    if not rolled:
        return
    if sf.player_can_play_dev(state, hero, "MONOPOLY"):
        pool = tuple(19 - h - b for h, b in zip(hand, bank))
        if min(pool) >= 0:
            for i, count in enumerate(pool):
                if count:
                    take = hand[:i] + (hand[i] + count,) + hand[i + 1:]
                    yield Supply(take, bank, Action(hero, T.PLAY_MONOPOLY, RESOURCES[i]), 0)
    if sf.player_can_play_dev(state, hero, "YEAR_OF_PLENTY"):
        for i, j in combinations_with_replacement(range(5), 2):
            if bank[i] and bank[j] > int(i == j):
                gain = tuple(int(k == i) + int(k == j) for k in range(5))
                draw = Action(hero, T.PLAY_YEAR_OF_PLENTY, (RESOURCES[i], RESOURCES[j]))
                yield Supply(exchange(hand, ZERO, gain), exchange(bank, gain, ZERO), draw, 0)


def _cost(moves, roads):
    cost = [roads, roads, 0, 0, 0]
    for move in moves:
        for i, amount in enumerate(BUILD_COSTS[move.action_type]):
            cost[i] += amount
    return tuple(cost)


def _networks(board, hero, depth):
    """Breadth first through two roads, then prioritize longest extensions."""
    yield board, ()
    frontier = [(board, ())]
    for n, budget in enumerate((24, 96, 84, 48)[:depth]):
        seen = set()
        children = []
        for parent, path in frontier:
            for edge in sorted(parent.buildable_edges(hero)):
                visited = frozenset(a.value for a in path) | {edge}
                if visited in seen or not connected(parent, hero, edge):
                    continue
                seen.add(visited)
                trial = parent.copy()
                trial.build_road(hero, edge)
                child = trial, path + (Action(hero, T.BUILD_ROAD, edge),)
                yield child
                children.append(child)
                if len(children) >= budget:
                    break
            if len(children) >= budget:
                break
        if n + 1 >= depth or not children:
            return
        frontier = sorted(children, key=lambda row: -row[0].road_lengths[hero])


def _staged(board, hero, need, path, price, source, original_holder):
    """Pay for a settlement first if it opens a port or cuts a rival's road."""
    if need <= 1 or sum(pair == (hero, "SETTLEMENT") for pair in board.buildings.values()) >= 5:
        return
    first_cost = _cost((), max(0, len(path) - source.free))
    cost = tuple(a + b for a, b in zip(first_cost, SETTLEMENT))
    can_cut = (original_holder != hero and board.road_color not in (None, hero)
               and board.road_lengths[hero] >= 5)
    if sum(source.hand) < sum(cost) + (0 if can_cut else 4 * (need - 1)):
        return
    for left, bank, pay in payments(cost, source.hand, source.bank, price, ZERO, True):
        for node in sorted(board.buildable_node_ids(hero)):
            if not can_cut and not any(node in nodes for nodes in board.map.port_nodes.values()):
                continue
            after = board.copy()
            after.build_settlement(hero, node)
            award = 2 * int(can_cut and after.road_color == hero)
            cheaper = rates(after, hero)
            if not award and price == cheaper:
                continue
            for pieces in buildings(after, hero, need - 1 - award):
                if fund(_cost(pieces, 0), left, bank, cheaper, ZERO):
                    if source.draw:
                        return source.draw
                    if source.free:
                        return path[0]
                    if pay:
                        return Action(hero, T.MARITIME_TRADE, pay)
                    return path[0] if path else Action(hero, T.BUILD_SETTLEMENT, node)


def witness(state, hero, hand, gap):
    """Find a legal first step. Future prompts reconstruct the continuation."""
    rolled = sf.player_has_rolled(state, hero)
    bank = tuple(state.resource_freqdeck)
    choices = tuple(supplies(state, hero, hand, bank, rolled))
    if not choices:
        return
    board = PlanningBoard.snapshot(state.board)
    price = rates(board, hero)
    army = (rolled and not state.is_road_building and sf.player_can_play_dev(state, hero, "KNIGHT")
            and army_possible(state, hero))
    knight = Action(hero, T.PLAY_KNIGHT_CARD, None)
    used = sum(c == hero for c in board.roads.values()) // 2
    depth = 0
    for source in choices:
        paid = min(3, sum(source.hand) // 2) if rolled else 0
        while paid and not fund((paid, paid, 0, 0, 0), source.hand, source.bank, price, ZERO):
            paid -= 1
        capacity = paid + source.free
        missing = gap - 2 * int(army and not source.draw)
        if board.road_color == hero or used + capacity < 5:
            capacity = min(capacity, source.free + (sum(source.hand) - 4 * missing) // 2)
        # A settlement can cut an existing holder and swing the award.
        # Include connections between two shorter roads in the upper bound.
        if not rolled:
            capacity = min(capacity, source.free)
        elif capacity and missing > 2 and sum(source.hand) < 4 * (missing - 2):
            capacity = 0
        depth = max(depth, capacity)
    depth = min(4, 15 - used, depth)
    if not rolled and (gap > 2 or board.road_color == hero or used + depth < 5):
        return

    @lru_cache(None)
    def paid_by(cost, free, with_knight):
        for source in choices:
            if source.free != free or with_knight and source.draw:
                continue
            payment = fund(cost, source.hand, source.bank, price, ZERO)
            if payment:
                return source, payment[2]

    @lru_cache(None)
    def staging(road_count, free, with_knight):
        cost = tuple(x + max(0, road_count - free) * int(i < 2) for i, x in enumerate(SETTLEMENT))
        return tuple(s for s in choices if s.free == free and not (with_knight and s.draw)
                     and fund(cost, s.hand, s.bank, price, ZERO))

    free_counts = sorted(set(source.free for source in choices))
    for after, path in _networks(board, hero, depth):
        award = 2 * int(board.road_color != hero and after.road_color == hero)
        if not rolled and award < gap:
            continue
        for free in free_counts:
            if free and (not path or (len(path) < free and award < gap and used + len(path) < 15
                                      and after.buildable_edges(hero))):
                continue
            for with_knight in ((False, True) if army and not free else (False,)):
                need = gap - award - 2 * with_knight
                for pieces in buildings(after, hero, need):
                    if not (path or pieces or with_knight):
                        continue
                    funded = paid_by(_cost(pieces, max(0, len(path) - free)), free, with_knight)
                    if funded:
                        source, trade = funded
                        if source.draw:
                            return source.draw
                        if free:
                            return path[0]
                        if trade:
                            return Action(hero, T.MARITIME_TRADE, trade)
                        return (path + pieces + (knight,))[0]
                if need > 1 and after.buildable_node_ids(hero):
                    for source in staging(len(path), free, with_knight):
                        move = _staged(after, hero, need, path, price, source, board.road_color)
                        if move:
                            return move


def finish(state, hero, actions, gap):
    """A guaranteed line supersedes the usual partner price only while acting."""
    kinds = {a.action_type for a in actions}
    if not state.is_road_building and not kinds.intersection((T.ROLL, T.END_TURN, T.CANCEL_TRADE)):
        return
    hand = tuple(sf.get_player_freqdeck(state, hero))
    # Sites already checks ordinary short lines. New geometry starts at a
    # settlement cut, three roads or an intermediate port.
    if not state.is_road_building and not any(
            sf.player_can_play_dev(state, hero, d) for d in ("MONOPOLY", "YEAR_OF_PLENTY", "ROAD_BUILDING")):
        if T.ROLL in kinds:
            return
        hands = [hand] + [exchange(hand, a.value[:5], a.value[5:10]) for a in actions
                          if a.action_type == T.CONFIRM_TRADE]
        largest = max(map(sum, hands))
        can_cut = (state.board.road_color not in (hero, None) and gap > 1 and
                   sum(c == hero for c in state.board.roads.values()) >= 10)
        if largest < (4 if can_cut else 6):
            return
        if not can_cut and (gap == 1 or largest < 8):
            price = rates(PlanningBoard.snapshot(state.board), hero)
            if not any(fund((3, 3, 0, 0, 0), h, state.resource_freqdeck, price, ZERO) for h in hands):
                return
    move = witness(state, hero, hand, gap)
    if T.CANCEL_TRADE not in kinds:
        return move if move in actions else None
    if move:
        return next(a for a in actions if a.action_type == T.CANCEL_TRADE)
    for action in actions:
        if action.action_type == T.CONFIRM_TRADE:
            received = exchange(hand, action.value[:5], action.value[5:10])
            if min(received) >= 0 and witness(state, hero, received, gap):
                return action


def chances(state, hero, hands, gap):
    """Union of funded routes by our roll, conditional on unchanged production."""
    rolls = (state.colors.index(hero) - state.current_turn_index) % len(state.colors)
    board = PlanningBoard.snapshot(state.board)
    forecast = RoundForecast(board, hero, rolls)
    bank = np.asarray(state.resource_freqdeck)
    income = np.minimum(forecast.income, bank)
    stock = bank - income
    available = income[None, :, :] + np.asarray(hands)[:, None, :]
    wins = np.zeros(available.shape[:2], dtype=bool)
    cheapest = []
    for line in lines(state, hero, gap, int(available.sum(axis=-1).max()), 2):
        if any(all(x <= y for x, y in zip(cost, line.cost)) for cost in cheapest):
            continue
        cheapest.append(line.cost)
        surplus = available - line.cost
        imports = np.maximum(-surplus, 0)
        exports = np.maximum(surplus, 0) // forecast.rates
        wins |= (imports <= stock).all(axis=-1) & (imports.sum(axis=-1) <= exports.sum(axis=-1))
    return tuple(float(forecast.probabilities[w].sum()) for w in wins)


def preserve(state, hero, move, gap):
    """A sale on someone else's turn can remove our best closing option."""
    hand = tuple(sf.get_player_freqdeck(state, hero))
    after = exchange(hand, move.value[5:10], move.value[:5])
    before, later = chances(state, hero, (hand, after), gap)
    return before >= .30 and (before - later >= .08 or before >= 1 - 1e-9 > later)


class Finisher(Sites):
    LABEL = "Sites multi-action finish"

    def decide(self, game, playable_actions):
        s, hero = game.state, self.color
        if (game.vps_to_win == 10 and len(s.colors) == 4 and not s.is_initial_build_phase
                and s.current_color() == hero and s.colors[s.current_turn_index] == hero):
            gap = 10 - sf.get_actual_victory_points(s, hero)
            if 1 <= gap <= 4:
                move = finish(s, hero, playable_actions, gap)
                if move:
                    self.last_search = None
                    return move
        return super().decide(game, playable_actions)


class Candidate(Finisher):
    LABEL = "Sites closing reserve"

    def decide(self, game, playable_actions):
        move = super().decide(game, playable_actions)
        s, hero = game.state, self.color
        if (move.action_type in (T.ACCEPT_TRADE, T.COUNTER_TRADE) and game.vps_to_win == 10
                and len(s.colors) == 4 and s.colors[s.current_turn_index] != hero):
            gap = 10 - sf.get_actual_victory_points(s, hero)
            if 1 <= gap <= 2 and preserve(s, hero, move, gap):
                return next(a for a in playable_actions if a.action_type == T.REJECT_TRADE)
        return move
