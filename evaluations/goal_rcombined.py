"""Research-only combination of calibrated search and economic trade forecasts."""
from .goal_rvaluelearn import Candidate as Search
from .goal_rfund import Candidate as Fund


class Candidate(Search, Fund):
    LABEL = "Calibrated search plus funding"
