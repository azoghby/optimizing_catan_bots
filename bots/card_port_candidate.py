"""Compare playing resource cards against what this seat can already fund at ports."""
from .player import BotPlayer as Incumbent


class BotPlayer(Incumbent):
    LABEL = "development port experiment"
    card_port_builds = True
