"""Keep Auction's first eight bids and prune low-value late prices."""
from catanatron.state_functions import get_actual_victory_points
from .goal_auction import Candidate as Auction
from .goal_opposition import history
from .goal_response import score


def rank(state, hero, choices):
    gain, terms = max(choices)
    if len(history(state, hero)) < 8 or get_actual_victory_points(state, hero) >= 8:
        return terms
    # Retain a large immediate gain even if a direct fill is unlikely.
    # A counter may still lead to a purchase. Never change the price order.
    if gain >= .5 or gain * score(state, hero, terms) >= .05:
        return terms


class Candidate(Auction):
    rank = staticmethod(rank)
