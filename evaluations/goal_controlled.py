"""Preserve the control except on low-output starts and verified tactical gaps."""
from .goal_floor import Candidate as Opening
from .goal_secure import Candidate as Conversion


class Candidate(Opening, Conversion):
    LABEL = "Expert guarded"
