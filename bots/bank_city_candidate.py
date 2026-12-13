"""Opt-in policy comparing a bank-funded city with an immediately available development draw."""
from .player import BotPlayer as Incumbent


class BotPlayer(Incumbent):
    LABEL = "bank-city experiment"
    compare_port_city = True
