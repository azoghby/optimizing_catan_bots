"""Combined public observation, sequential trade checks and tactical defense."""
from .goal_inference import Candidate as Observation
from .goal_repeat import Candidate as Exchanges
from .goal_defense import Candidate as Defense


class Candidate(Observation, Exchanges, Defense):
    LABEL = "Expert field"
