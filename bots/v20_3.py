"""Transfer the verified closing search to Fast without speculative rollouts."""
from time import monotonic

from catanatron.state_functions import get_actual_victory_points

from .v20 import Fast
from .v20_2 import winning_line


class Fast23(Fast):
    LABEL = "Fast 20.3"
    closing_budget = .1

    def decide(self, game, playable_actions):
        if (len(playable_actions) > 1 and len(game.state.colors) == 4
                and game.vps_to_win == 10 and get_actual_victory_points(game.state, self.color) >= 8):
            line = winning_line(game, monotonic() + self.closing_budget)
            if line:
                return line[0]
        return super().decide(game, playable_actions)
