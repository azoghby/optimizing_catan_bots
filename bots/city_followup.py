"""Experimental city placement using the next round's access to useful builds."""
from catanatron.models.enums import ActionType as T
from catanatron.state_functions import get_actual_victory_points, get_player_freqdeck, player_key

from .land_strategy import CITY, DEVELOPMENT, ROAD_SETTLEMENT, SETTLEMENT
from .player import BotPlayer as Incumbent
from .production_forecast import RoundForecast


def city_options(game, chosen, actions):
    cities = [a for a in actions if a.action_type == T.BUILD_CITY]
    if chosen.action_type != T.BUILD_CITY or len(cities) < 2:
        return []
    state, color = game.state, chosen.color
    points = get_actual_victory_points(state, color)
    if points + 1 >= game.vps_to_win:
        return []
    board = state.board
    hand = tuple(h - n for h, n in zip(get_player_freqdeck(state, color), CITY))
    city_count = sum(owner == color and kind == "CITY" for owner, kind in board.buildings.values())
    goals = []
    if city_count + 1 < 4:
        goals.append((CITY, 1.))
    if board.buildable_node_ids(color):
        goals.append((SETTLEMENT, 1.))
    elif state.player_state[f"{player_key(state, color)}_ROADS_AVAILABLE"]:
        # Include a road-plus-house only if one legal road can actually open a site.
        for edge in board.buildable_edges(color):
            trial = board.copy()
            trial.build_road(color, edge)
            if trial.buildable_node_ids(color):
                goals.append((ROAD_SETTLEMENT, 1.))
                break
    if len(state.development_listdeck):
        goals.append((DEVELOPMENT, .65))
    if not goals:
        return []

    results = []
    for action in cities:
        upgraded = board.copy()
        upgraded.build_city(color, action.value)
        forecast = RoundForecast(upgraded, color, len(state.colors))
        access = max(weight * forecast.chance(hand, cost) for cost, weight in goals)
        results.append((action, access))
    return results


class BotPlayer(Incumbent):
    LABEL = "city follow-up experiment"

    def decide(self, game, playable_actions):
        chosen = super().decide(game, playable_actions)
        if chosen.action_type != T.BUILD_CITY:
            return chosen
        choices = city_options(game, chosen, playable_actions)
        if choices:
            best, probability = max(choices, key=lambda item: item[1])
            original = dict(choices)[chosen]
            # Keep the incumbent's longer-term production and robber judgment on close calls.
            if probability > original + .06:
                return best
        return chosen
