"""Stress application beyond the first project decision."""
from .goal_v3strategy import Candidate as First


class Candidate(First):
    LABEL = 'V3 repeated project decision'
    first_only = False
