"""Experimental pre-roll timing when dice can change the best development play."""
from catanatron.models.enums import ActionType as T
from catanatron.state_functions import get_actual_victory_points, player_num_resource_cards

from .player import BotPlayer as Incumbent


def before_roll(game, chosen, actions):
    if chosen.action_type not in (T.PLAY_KNIGHT_CARD, T.PLAY_ROAD_BUILDING):
        return chosen
    roll = next((a for a in actions if a.action_type == T.ROLL), None)
    if roll is None:
        return chosen
    state, color = game.state, chosen.color
    # Preserve the incumbent's ability to claim a winning award before the roll.
    if get_actual_victory_points(state, color) + 2 >= game.vps_to_win:
        return chosen
    if chosen.action_type == T.PLAY_ROAD_BUILDING:
        # No other seat can spend a road between this roll and our next choice.
        return roll
    if player_num_resource_cards(state, color) != state.discard_limit:
        return chosen
    board = state.board
    tile = board.map.land_tiles[board.robber_coordinate]
    own_units = sum(1 + (piece[1] == "CITY") for node in tile.nodes.values()
                    if (piece := board.buildings.get(node)) and piece[0] == color)
    restored = own_units * (6 - abs(7 - tile.number)) / 36 if tile.number else 0
    if (state.discard_limit + 1) // 2 / 6 > restored and any(
            player_num_resource_cards(state, c) for c in state.colors if c != color):
        return roll
    return chosen


class BotPlayer(Incumbent):
    LABEL = "development timing experiment"

    def decide(self, game, playable_actions):
        chosen = super().decide(game, playable_actions)
        return before_roll(game, chosen, playable_actions)
