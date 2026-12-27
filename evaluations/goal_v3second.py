"""Simple hold at an eligible second or third development draw, no follow-up."""
from .goal_v3pivot import Candidate as Pivot


class Candidate(Pivot):
    LABEL = 'V3 second or third draw hold'
    PLAN = False
