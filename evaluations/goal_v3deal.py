"""Isolated interaction trial for rival funding and selective retries."""
from .goal_v3market import Candidate as Market
from .goal_v3trade import Candidate as Trade


class Candidate(Trade, Market):
    # Trade wraps the shared champion's final decision. Market handles only
    # ordinary proposals routed through self.rank, leaving proof moves intact.
    LABEL = 'Auction V3 selective deals'
