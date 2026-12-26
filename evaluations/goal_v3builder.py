"""Combine return placement timing and first-city targeting in isolation."""
from .goal_v3draft import Candidate as Draft
from .goal_v3yield_site import Candidate as Upgrade


class Candidate(Draft, Upgrade):
    LABEL = 'Auction V3 two-stage production'
