"""Ablate public inference from the four-world search."""
from .goal_fastsearch import Candidate as ShortSearch


class Candidate(ShortSearch):
    def observe_openhex(self, game, events):
        self._observed = None
