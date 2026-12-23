"""Short paired observer search with tactical conversion checks."""
from .goal_fastsearch import Candidate as Search
from .goal_secure import Candidate as Conversion


class Candidate(Conversion, Search):
    LABEL = "Expert search and conversion"
