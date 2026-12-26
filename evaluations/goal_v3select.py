"""Test the two production interventions with selective premium retries."""
from .goal_v3builder import Candidate as Builder
from .goal_v3market import Candidate as Market


class Candidate(Builder, Market):
    LABEL = 'Auction V3 production and selective negotiation'
