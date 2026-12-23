"""Test the aggressive market maker in every seat, keeping fastsearch board play."""
from .goal_fastsearch import Candidate as Search
from .goal_opposition import Rival


class Candidate(Rival, Search):
    def style(self, state):
        return 0
