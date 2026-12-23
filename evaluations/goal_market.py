"""Test both pricing changes together with the combined search and threat checks."""
from .goal_payment import Candidate as Payment
from .goal_premium import Candidate as Premium
from .goal_guarded import Candidate as Guarded


class Candidate(Payment, Premium, Guarded):
    pass
