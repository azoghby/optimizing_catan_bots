"""Evaluate forecast-aware bidding underneath the proven finish check."""
from .goal_rproof import Candidate as Proof
from .goal_rfund import Candidate as Fund


class Candidate(Proof, Fund):
    LABEL = "Proof plus city funding"
