"""Stress test for tables with scarce premium buyers. No opponent identity inputs."""
from random import Random

from catanatron.models.enums import ActionType as T
from catanatron.state_functions import get_player_freqdeck
from .goal_opposition import Rival, valuation
from bots.v23 import exchange


class Selective(Rival):
    limit = 2
    threshold = float('inf')
    role = 1

    def style(self, state):
        return self.role

    def decide(self, game, actions):
        move = super().decide(game, actions)
        if move.action_type != T.ACCEPT_TRADE:
            return move
        gain, cost = move.value[:5], move.value[5:10]
        if sum(cost) <= sum(gain):
            return move
        state = game.state
        value = valuation(state, self.color)
        hand = tuple(get_player_freqdeck(state, self.color))
        if value(exchange(hand, cost, gain)) - value(hand) >= self.threshold:
            return move
        return next(a for a in actions if a.action_type == T.REJECT_TRADE)


class Bargainer(Selective):
    role = 2
    threshold = .55


class Seller(Selective):
    role = 0
    limit = 4


def field_for(seed, seat):
    policies = [Selective, Bargainer, Seller]
    Random(f'resistant:{seed}').shuffle(policies)
    policies.insert(seat, None)
    return tuple(policies)
