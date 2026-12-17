"""Isolated opening and closing experiments for the offline v18 league."""
from collections import Counter
from functools import lru_cache

import numpy as np
from catanatron.models.enums import ActionType as T, RESOURCES
from catanatron.state_functions import get_actual_victory_points, get_player_freqdeck

from .land_strategy import CITY, ROAD_SETTLEMENT, SETTLEMENT, LandPlan
from .production_forecast import RoundForecast
from .trade_policy import PublicSeat, TradeTable
from .v18 import BotPlayer


def funded(cards, rates, cost):
    """Feasibility per dice scenario after integer bank or port trades."""
    delta = cards - cost
    exports = (np.maximum(delta, 0) // rates).sum(axis=-1)
    return exports >= np.maximum(-delta, 0).sum(axis=-1)


@lru_cache(maxsize=1)
def opening_rolls():
    # The same futures for every action. Leave the game's RNG untouched.
    return np.random.default_rng(18061).integers(1, 7, (512, 12, 2)).sum(axis=-1)


def early_point(land, first, node, seat):
    """Discounted chance of funding a point by each of our first three turns.

    Hold the public board fixed and save the starting cards for the build.
    This omits trades with opponents, robber moves, discards and bank shortages.
    """
    economy = land.draft.economy
    payout = np.zeros((13, 5), dtype=np.int16)
    for site in (first, node):
        for tile in land.board.map.adjacent_tiles[site]:
            if tile.resource:
                payout[tile.number, RESOURCES.index(tile.resource)] += 1
    cards = payout[opening_rolls()].cumsum(axis=1, dtype=np.int16)[:, seat::4]
    cards += economy.starting[node]
    rates = np.minimum(economy.port_rates[first], economy.port_rates[node])
    ready = funded(cards, rates, CITY)
    roads = land.draft.expansion_roads(node)
    if roads <= 1:
        ready |= funded(cards, rates, ROAD_SETTLEMENT if roads else SETTLEMENT)
    return float(ready.mean(axis=0) @ [.25, .40, .35])


class OpeningPlayer(BotPlayer):
    LABEL = "v18 opening"

    def decide(self, game, playable_actions):
        baseline = super().decide(game, playable_actions)
        state = game.state
        if (not state.is_initial_build_phase or len(state.colors) != 4 or game.vps_to_win != 10
                or baseline.action_type != T.BUILD_SETTLEMENT):
            return baseline
        board = state.board
        own = [n for n, (c, _) in board.buildings.items() if c == self.color]
        if len(own) != 1:
            return baseline
        first = own[0]
        seats = tuple(PublicSeat(c, 0, 0) for c in state.colors)
        table = TradeTable(seats, self.color, initial=True)
        land = LandPlan(self.color, (0,)*5, board, table, Counter(board.map.node_production[first]))
        seat = state.colors.index(self.color)
        # Preserve the original draft's long-term production and denial values.
        draft = {a: land.opening_site(a.value) for a in playable_actions}
        shortlist = sorted(draft, key=draft.get, reverse=True)[:5]
        if baseline not in shortlist:
            return baseline
        scores = {a: draft[a] + .35 * early_point(land, first, a.value, seat) for a in shortlist}
        winner = max(shortlist, key=scores.get)
        return winner if scores[winner] > scores[baseline] + .005 else baseline


def last_point(board, color, node, left):
    """Union of routes to the final point over four rolls after upgrading a city."""
    trial = board.copy()
    trial.build_city(color, node)
    forecast = RoundForecast(trial, color, 4)
    cards = forecast.income + left
    ready = np.zeros(len(cards), dtype=bool)
    own = Counter(kind for c, kind in trial.buildings.values() if c == color)
    if own["SETTLEMENT"] and own["CITY"] < 4:
        ready |= funded(cards, forecast.rates, CITY)
    if trial.buildable_node_ids(color):
        ready |= funded(cards, forecast.rates, SETTLEMENT)
    elif (sum(c == color for c in trial.roads.values()) < 30
          and any(n in trial.board_buildable_ids for edge in trial.buildable_edges(color) for n in edge)):
        ready |= funded(cards, forecast.rates, ROAD_SETTLEMENT)
    return float(forecast.probabilities[ready].sum())


class EndgamePlayer(BotPlayer):
    LABEL = "v18 last city"

    def decide(self, game, playable_actions):
        baseline = super().decide(game, playable_actions)
        state = game.state
        if (baseline.action_type != T.BUILD_CITY or game.vps_to_win != 10
                or len(state.colors) != 4 or get_actual_victory_points(state, self.color) != 8):
            return baseline
        cities = [a for a in playable_actions if a.action_type == T.BUILD_CITY]
        if len(cities) < 2:
            return baseline
        # Keep the same payment, road network, ports and immediate point.
        # A follow-up requiring four or more cards may already be funded.
        left = tuple(h-c for h, c in zip(get_player_freqdeck(state, self.color), CITY))
        if sum(left) >= 4:
            return baseline
        scores = {a: last_point(state.board, self.color, a.value, left) for a in cities}
        best = max(cities, key=scores.get)
        return best if scores[best] > scores[baseline] + .035 else baseline
