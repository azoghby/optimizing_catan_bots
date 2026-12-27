"""Independent second screen of bank-relative quotes with incoming trade checks."""
from .goal_v3accept import Candidate as Accept
from .goal_v3price import Candidate as Price


class Candidate(Accept, Price):
    LABEL = 'Auction V3 negotiated terms'
