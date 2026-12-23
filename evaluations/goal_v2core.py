"""Check proven wins, then exact Monopoly recovery, then risk-adjusted exchanges."""
from .goal_v2win import Candidate as Win
from .goal_v2dev import Candidate as Monopoly
from .goal_v2threat import Candidate as Threat
from .goal_v2bargain import Candidate as Bargain
from .goal_v2margin import Candidate as Margin


class Candidate(Win, Monopoly, Threat, Bargain, Margin):
    LABEL = "Auction V2 core"
    reprice = True
