"""Combine public robber targeting and discard planning on disjoint decisions."""
from catanatron.models.enums import ActionType as T
from .v20_7 import Fast27
from .v20_8 import Fast28


class Fast29(Fast27):
    LABEL = "Fast 20.9"

    def select_move(self, color, hand, board, actions, offered, table):
        if actions[0].action_type == T.DISCARD_RESOURCE:
            return Fast28.select_move(color, hand, board, actions, offered, table)
        return super().select_move(color, hand, board, actions, offered, table)
