"""Auction V2 experiment. Skip ordinary quotes that fail our best-case closing test."""

from catanatron.state_functions import get_actual_victory_points, get_visible_victory_points

from .goal_opposition import history
from .goal_v2margin import price
from .goal_v2sites import Candidate as Sites


def could_close(score, terms, minimum_points):
    """Upper bound on our own-turn margin before observing who accepts.

    goal_opposition.bid adds a parity preference to the rank score. The
    closing model prices only the change in hand value. Its opponent cost
    is nonnegative and its point penalty cannot improve with more points.
    """
    net = sum(terms[5:]) - sum(terms[:5])
    gain = score - (.12 if net == 0 else 0.)
    margin = price(gain, net, minimum_points, benefit=0., active=True)
    # Keep numerical ties so rounding cannot suppress a marginal confirmation.
    return margin >= .01 - 1e-10


class Candidate(Sites):
    LABEL = "Auction V2 closing-aware quotes"

    def rank(self, state, hero, choices):
        if get_actual_victory_points(state, hero) >= 7:
            return max(choices)[1]
        floor = min(get_visible_victory_points(state, c) for c in state.colors if c != hero)
        cap = self.limit if self.limit is not None else 12
        remaining = max(0, cap - len(history(state, hero)))
        # Do not let skipping an impossible price extend the original menu.
        for score, terms in sorted(choices, reverse=True)[:remaining]:
            if could_close(score, terms, floor):
                return terms
        return None
