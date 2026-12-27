"""Test economic prices alongside a first-purchase expansion comparison."""
from time import monotonic

from catanatron.models.enums import ActionType as T
from .goal_v3terms import Candidate as Terms
from .goal_v3expand import expand


class Candidate(Terms):
    LABEL = 'Auction V3 terms and early expansion'
    plan_expired = None

    def decide(self, game, playable_actions):
        move = super().decide(game, playable_actions)
        if (move.action_type != T.BUY_DEVELOPMENT_CARD or game.vps_to_win != 10
                or len(game.state.colors) != 4):
            return move
        deadline = monotonic() + .04
        change = expand(game.state, self.color, playable_actions, deadline, 1)
        if monotonic() >= deadline:
            if self.plan_expired is not None:
                self.plan_expired()
            return move
        return change.action if change else move
