"""R25 isolate adding the return settlement adjustment to Core."""
from .goal_v2core import Candidate as Core
from .goal_v2land import Candidate as Land


class Candidate(Land, Core):
    LABEL = "Auction V2 sites"
