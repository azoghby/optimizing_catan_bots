"""OpenHex portfolio combining the port draft, purchase offers and Monopoly."""
from .goal_opening import Candidate as Draft
from .goal_trade import Candidate as Broker
from .goal_tactics import Candidate as Tactics


class Candidate(Draft, Broker, Tactics):
    LABEL = "Expert portfolio"
