"""Ablation of the smaller offer budget without the response predictor."""
from .goal_auction import Candidate as Auction


class Candidate(Auction):
    limit = 6
