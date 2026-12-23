"""Exact Monopoly finishes and pass-only road protection."""
from .goal_race import Candidate as Defense
from .goal_finish import Candidate as Finish


class Candidate(Defense, Finish):
    LABEL = "Expert closing tactics"
