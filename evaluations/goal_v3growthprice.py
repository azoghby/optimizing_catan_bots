"""Apply the one-round city plan, then recheck any remaining supplier acceptances."""
from .goal_v3supplier import Candidate as Supplier
from .goal_v3city import Candidate as City


class Candidate(Supplier, City):
    LABEL = 'Auction V3 city and supplier'
