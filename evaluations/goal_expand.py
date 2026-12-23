"""Fund the third settlement and protect the payment plan on a near-tied draft."""
from .goal_secure import Candidate as Conversion
from .goal_space import Candidate as Room
from .goal_settle import Candidate as Bundle


class Candidate(Room, Bundle, Conversion):
    LABEL = "Expert expansion"
