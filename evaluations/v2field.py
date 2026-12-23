"""Reproducible holdout table. Policies receive only the standard filtered seat view."""
from random import Random

from bots.practice import Normal
from .eval_trade_styles import styled_decision
from .goal_auction import Candidate as Auction
from .goal_opposition import Rival


class Skeptic(Normal):
    def decide(self, game, actions):
        return styled_decision("wheat_premium", super(), game, actions)


class Dealer(Rival):
    def style(self, state):
        return 2


def field_for(seed, seat):
    """Keep one of each style regardless of hero seat. Never pass seed to a bot."""
    policies = [Auction, Skeptic, Dealer]
    Random(f"transfer:{seed}").shuffle(policies)
    policies.insert(seat, None)
    return tuple(policies)
