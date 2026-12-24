"""R25 isolate adding scarcity pricing to Core."""
from .goal_v2core import Candidate as Core
from .goal_v2scarcity import rank


class Candidate(Core):
    rank = staticmethod(rank)
    LABEL = "Auction V2 market"
