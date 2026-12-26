"""Price the first offer from conservatively inferred stock, then protect draw timing."""
from .goal_v3sequence import Candidate as Sequence
from .goal_v3surplus import Candidate as Surplus


class Candidate(Sequence,Surplus):
    LABEL='Auction V3 development and supply'
