"""Test end-of-turn reserve protection alongside trade decisions."""
from .goal_v3plan import Candidate as Plan
from .goal_v3trade import Candidate as Trade


class Candidate(Plan, Trade):
    LABEL = 'Auction V3 trade and reserve'
