"""Narrow Monopoly revision. Keep normal valuations outside verified finishes."""
from catanatron.models.enums import ActionType as T
from bots.practice import Expert
from .goal_tactics import monopoly_finish, public_pool


class Candidate(Expert):
    def select_move(self, color, hand, board, actions, offered, table):
        move = super().select_move(color, hand, board, actions, offered, table)
        kinds = {a.action_type for a in actions}
        if T.PLAY_MONOPOLY in kinds and T.END_TURN in kinds:
            pool = public_pool(color, hand, table)
            if pool is not None:
                return monopoly_finish(color, hand, board, actions, table, pool, move) or move
        return move
