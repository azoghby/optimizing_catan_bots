"""Isolate the cost of a future bank exchange when proposing an off-turn counter."""

from collections import Counter

from catanatron import state_functions as sf
from catanatron.models.enums import ActionType as T

from bots.endgame import rates
from bots.land_strategy import CITY, DEVELOPMENT, ROAD, SETTLEMENT
from bots.v23 import exchange
from .goal_v2sites import Candidate as Sites

CARD = .095


def progress(hand, cost, value, prices, bank):
    """Charge only net cards consumed by useful conversions, cheapest first."""
    missing = available = 0
    fees = []
    for held, need, rate, stock in zip(hand, cost, prices, bank):
        if held < need:
            missing += need - held
            available += min(need - held, stock)
        else:
            fees.extend([rate - 1] * ((held - need) // rate))
    used = sorted(fees)[:available]
    remaining = missing - len(used)
    return max(0., value - CARD * sum(used)) / (1 + remaining) ** 2


def forecast(state, hero):
    """Use the same projects and hand-value units as the ordinary bidder."""
    board = state.board
    buildings = Counter(kind for color, kind in board.buildings.values() if color == hero)
    costs = []
    if buildings['SETTLEMENT'] and buildings['CITY'] < 4:
        costs.append((CITY, 1.48))
    if buildings['SETTLEMENT'] < 5 and board.buildable_node_ids(hero):
        costs.append((SETTLEMENT, 1.42))
    if state.development_listdeck:
        costs.append((DEVELOPMENT, .89))
    if sum(c == hero for c in board.roads.values()) < 30 and board.buildable_edges(hero):
        costs.append((ROAD, .46))
    prices = rates(board, hero)

    def evaluate(hand):
        scores = [progress(hand, cost, weight, prices, state.resource_freqdeck)
                  for cost, weight in costs]
        return max(scores, default=0.) + .22 * sum(scores) + CARD * sum(hand)

    return evaluate


def worthwhile(state, hero, terms):
    # Counter terms are in the active player's orientation. We receive first.
    take, pay = terms[:5], terms[5:10]
    hand = tuple(sf.get_player_freqdeck(state, hero))
    value = forecast(state, hero)
    rival = state.colors[state.current_turn_index]
    points = sf.get_visible_victory_points(state, rival)
    return value(exchange(hand, pay, take)) - value(hand) > .11 + .09 * max(0, points - 5)


class Candidate(Sites):
    LABEL = "Auction V2 counteroffer conversion cost"

    def decide(self, game, playable_actions):
        move = super().decide(game, playable_actions)
        if (move.action_type == T.COUNTER_TRADE
                and game.state.colors[game.state.current_turn_index] != self.color
                and not worthwhile(game.state, self.color, move.value)):
            return next(a for a in playable_actions if a.action_type == T.REJECT_TRADE)
        return move
