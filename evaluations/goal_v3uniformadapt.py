"""Uniform supplier feasibility with anonymous within-game reply updates."""
from .goal_v3uniform import Candidate as Uniform


class Candidate(Uniform):
    LABEL = 'Auction V3 uniform supplier learning'
    adapt = True
