"""Core with supplier-specific refusal memory."""
from .goal_v2core import Candidate as Core
from .goal_v2trim import Candidate as Trim


class Candidate(Core, Trim):
    LABEL = "Auction V2 lean"
