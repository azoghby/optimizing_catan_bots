from catanatron.models.player import Player
from catanatron.models.enums import ActionType
from catanatron.state_functions import get_player_freqdeck
from bot import choose


class WinterPlayer(Player):
    LABEL = "Winter"

    def decide(self, game, playable_actions):
        state = game.state
        offered = False
        for record in reversed(state.action_records):
            if record.action.action_type == ActionType.END_TURN:
                break
            if record.action.color == self.color and record.action.action_type == ActionType.OFFER_TRADE:
                offered = True
                break
        return choose(self.color, get_player_freqdeck(state, self.color), state.board,
                      playable_actions, offered)
