"""Full late-game trial with a comparison against executing trades at home."""
from .goal_finishline import Candidate as Finish
from .goal_port import Candidate as Port


class Candidate(Port, Finish):
    pass
