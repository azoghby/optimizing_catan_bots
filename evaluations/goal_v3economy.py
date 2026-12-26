"""Add selective retries to the purchase and reserve comparison."""
from .goal_v3budget import Candidate as Budget
from .goal_v3market import Candidate as Market


class Candidate(Budget, Market):
    LABEL = 'Auction V3 trade, reserve and repricing'
