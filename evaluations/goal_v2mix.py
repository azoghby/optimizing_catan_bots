"""Combined trial with protected immediate finishes outside the bargaining layers."""
from .goal_v2win import Candidate as Win
from .goal_v2package import Candidate as Market
from .goal_v2margin import Candidate as Margin


class Candidate(Win, Market, Margin):
    LABEL = "Auction V2 exchange trial"
