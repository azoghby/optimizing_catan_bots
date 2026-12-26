"""Matched city-plan comparator. Same entry, no protection or closing bid."""
from .goal_v3city import Candidate as City


class Candidate(City):
    LABEL = 'V3 one city hold'
    CONTINUE = False
