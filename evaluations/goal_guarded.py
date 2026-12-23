"""Measure combined trade and endgame checks against their separate components."""
from .goal_selective import Candidate as Selective
from .goal_swing import Candidate as Swing


class Candidate(Swing, Selective):
    pass
