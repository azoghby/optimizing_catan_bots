"""Scale robber pressure by relative rival strength from public positions."""
from math import exp

from catanatron.models.enums import ActionType as T
from catanatron.state_functions import get_visible_victory_points
from .bot import choose
from .v20_5 import Fast25
from .v20_public import design, WEIGHTS


def pressure(state, hero):
    logits = {c: sum(a*b for a, b in zip(row, WEIGHTS, strict=True))
              for c, row in zip(state.colors, design(state)) if c != hero}
    best = max(logits.values())
    return {c: exp((v-best)/2) for c, v in logits.items()}


class Fast27(Fast25):
    LABEL = "Fast"

    def decide(self, game, playable_actions):
        state = game.state
        self.pressure = None
        if (len(state.colors) == 4 and game.vps_to_win == 10
                and playable_actions[0].action_type == T.MOVE_ROBBER
                and max(get_visible_victory_points(state, c) for c in state.colors) >= 4):
            self.pressure = pressure(state, self.color)
        return super().decide(game, playable_actions)

    def select_move(self, color, hand, board, actions, offered, table):
        if self.pressure:
            return choose(color, hand, board, actions, offered, table, self.pressure)
        return super().select_move(color, hand, board, actions, offered, table)
