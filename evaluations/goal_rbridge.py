"""Preserve one further extension when competing for Longest Road."""

from catanatron import state_functions as sf
from catanatron.models.enums import Action, ActionType as T

from bots.endgame import rates
from bots.land_strategy import CITY, SETTLEMENT, ROAD
from bots.turn_search import fund
from bots.v20_5 import PlanningBoard
from .goal_rguard import capture_in_two
from .goal_v2sites import Candidate as Sites
from .hexbridge.agent import connected


def advancing(board, hero, depth, preferred):
    """Funded roads only. Search length-increasing prefixes, preferring Sites on ties."""
    seen = set()
    front = [(board, ())]
    for _ in range(depth):
        next_layer = []
        for parent, path in front:
            for edge in sorted(parent.buildable_edges(hero), key=lambda e: (e != preferred, e)):
                key = frozenset((*path, edge))
                if key in seen or not connected(parent, hero, edge):
                    continue
                seen.add(key)
                if len(seen) > 256:
                    return
                child = parent.copy()
                child.build_road(hero, edge)
                if child.road_lengths[hero] <= parent.road_lengths[hero]:
                    continue
                result = child, path + (edge,)
                yield result
                next_layer.append(result)
        front = next_layer


def next_road(state, hero, actions, original):
    """Choose a better funded branch or raise a vulnerable lead by one."""
    if (state.is_initial_build_phase or state.is_road_building or len(state.colors) != 4
            or state.colors[state.current_turn_index] != hero or state.current_color() != hero
            or original.action_type not in (T.BUILD_ROAD, T.END_TURN, T.OFFER_TRADE)
            or not any(a.action_type == T.END_TURN for a in actions)):
        return None
    before = state.board
    length = before.road_lengths.get(hero, 0)
    holder = before.road_color
    pieces = state.player_state[sf.player_key(state, hero) + "_ROADS_AVAILABLE"]
    points = sf.get_actual_victory_points(state, hero)
    if (not holder or length < 4 or not pieces or points < 4
            or points >= (9 if holder == hero else 8)):
        return None
    hand = tuple(sf.get_player_freqdeck(state, hero))
    prices = rates(before, hero)

    def payment(cost):
        return fund(cost, hand, state.resource_freqdeck, prices, (0,) * 5)

    if not payment(ROAD):
        return None
    board = PlanningBoard.snapshot(before)
    if holder == hero:
        # Do not displace a bank-funded city or settlement.
        own = [kind for c, kind in board.buildings.values() if c == hero]
        if ("SETTLEMENT" in own and own.count("CITY") < 4 and payment(CITY)
                or own.count("SETTLEMENT") < 5 and board.buildable_node_ids(hero)
                and payment(SETTLEMENT)):
            return None
        danger = any(r != hero and board.road_lengths.get(r, 0) >= length - 1
                     and capture_in_two(board, r) <= 2 for r in state.colors)
        if not danger:
            return None
        target, depth = length + 1, 1
    else:
        if original.action_type != T.BUILD_ROAD or pieces < 2:
            return None
        # Do not start a speculative race. Improve the route Sites already chose.
        target = board.road_length + 2
        depth = next((n for n in range(min(3, pieces), 1, -1)
                      if payment((n, n, 0, 0, 0))), 0)
        if depth == 0:
            return None

    preferred = original.value if original.action_type == T.BUILD_ROAD else None
    for trial, path in advancing(board, hero, depth, preferred):
        if trial.road_lengths[hero] < target:
            continue
        if path[0] == preferred:
            return None
        move = Action(hero, T.BUILD_ROAD, path[0])
        if move in actions:
            return move
        exchange = payment(ROAD)[2]
        if exchange is not None:
            swap = Action(hero, T.MARITIME_TRADE, exchange)
            if swap in actions:
                return swap
    return None


class Candidate(Sites):
    LABEL = "Auction V2 road continuation"

    def decide(self, game, playable_actions):
        original = super().decide(game, playable_actions)
        if game.vps_to_win != 10:
            return original
        return next_road(game.state, self.color, playable_actions, original) or original
