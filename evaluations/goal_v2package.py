"""Combine the R21 off-turn negotiation, tactical defense and Monopoly trials."""
from .goal_v2bargain import Candidate as Bargain
from .goal_v2dev import Candidate as Dev
from .goal_v2threat import Candidate as Threat


class Candidate(Threat, Dev, Bargain):
    LABEL = "Auction tactical negotiation"
