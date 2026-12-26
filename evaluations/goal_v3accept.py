"""Frozen V2.2 plus the V3trade margin on incoming acceptances only."""
from catanatron.models.enums import ActionType as T

from .goal_auctionv22 import Candidate as Frozen
from .goal_v3trade import margin


class Candidate(Frozen):
    LABEL = 'Auction V3 incoming trade risk'

    def decide(self, game, playable_actions):
        move = super().decide(game, playable_actions)
        s = game.state
        if (move.action_type != T.ACCEPT_TRADE or game.vps_to_win != 10
                or len(s.colors) != 4 or s.colors[s.current_turn_index] == self.color):
            return move
        if (margin(game, move, getattr(self, '_hand_memory', None)) or 0.) <= 0:
            return move
        return next((a for a in playable_actions if a.action_type == T.REJECT_TRADE), move)
