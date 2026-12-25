"""Experimental exemption for a newly funded road and settlement on our turn."""
from bots.endgame import rates
from bots.land_strategy import ROAD_SETTLEMENT
from bots.v23 import exchange, shortage
from .goal_auctionv22 import Candidate as Funded
from .goal_rfund import costly
from .hexbridge.agent import connected


def linked(state, hero, hand, pay, take):
    if state.colors[state.current_turn_index] != hero:
        return False
    after = exchange(hand, pay, take)
    if min(after) < 0 or sum(after) < sum(ROAD_SETTLEMENT):
        return False
    board = state.board
    prices, bank = rates(board, hero), state.resource_freqdeck
    if (shortage(after, ROAD_SETTLEMENT, prices, bank)
            or not shortage(hand, ROAD_SETTLEMENT, prices, bank)):
        return False
    # The engine stores each road in both directions.
    if (sum(c == hero for c in board.roads.values()) >= 30
            or sum(b == (hero, 'SETTLEMENT') for b in board.buildings.values()) >= 5):
        return False
    new_sites = board.board_buildable_ids.difference(board.buildable_node_ids(hero))
    return any((a in new_sites or b in new_sites) and connected(board, hero, (a, b))
               for a, b in board.buildable_edges(hero))


class Candidate(Funded):
    LABEL = "City funding with connected expansion"

    @staticmethod
    def veto(state, hero, hand, pay, take):
        return costly(state, hero, hand, pay, take) and not linked(state, hero, hand, pay, take)
