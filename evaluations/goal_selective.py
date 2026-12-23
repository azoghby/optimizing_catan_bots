"""Pair the off-turn development offer filter with fast closing search."""
from .goal_finishline import Candidate as Finish
from .goal_liquidity import Candidate as Liquidity


class Candidate(Liquidity, Finish):
    pass
