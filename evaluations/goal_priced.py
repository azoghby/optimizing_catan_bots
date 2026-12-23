"""Prioritize affordable, useful offers within a smaller shared turn deadline."""
from .goal_auction import Candidate as Auction
from .goal_response import score


def rank(state, hero, choices):
    # A low chance of direct execution can still elicit a useful counter.
    # Preserve part of the intrinsic price to retain that possibility.
    def expected(entry):
        value, terms = entry
        return value * (.18 + score(state, hero, terms)), terms

    return max(map(expected, sorted(choices, reverse=True)[:12]))[1]


class Candidate(Auction):
    rank = staticmethod(rank)
    limit = 6
