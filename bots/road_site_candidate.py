"""Experimental road-versus-settlement comparisons for offline evaluation."""
from catanatron.models.enums import ActionType as T
from catanatron.state_functions import get_player_freqdeck
from catanatron.state_functions import get_actual_victory_points, get_visible_victory_points
from .card_memory import COST
from .midgame_policy import options
from .player import BotPlayer as Incumbent
from .production_forecast import RoundForecast


def road_context(game, road):
    """Use only public board changes and the acting seat's resources."""
    board, actor = game.state.board, road.color
    trial = board.copy()
    trial.build_road(actor, road.value)
    if trial.road_color == actor and board.road_color != actor:
        return "award"
    wood, brick, sheep, wheat, _ = get_player_freqdeck(game.state, actor)
    if wood >= 2 and brick >= 2 and sheep and wheat:
        return "both_affordable"
    if set(trial.buildable_node_ids(actor)) - set(board.buildable_node_ids(actor)):
        return "new_site"
    return "extension"


def follow_up(game, first, second):
    actor = first.color
    board = game.state.board.copy()
    if first.action_type == T.BUILD_SETTLEMENT:
        board.build_settlement(actor, first.value)
        if second.value not in board.buildable_edges(actor):
            return 0.
    else:
        board.build_road(actor, first.value)
    remaining = tuple(n - cost for n, cost in zip(get_player_freqdeck(game.state, actor),
                                                  COST[first.action_type]))
    return RoundForecast(board, actor, len(game.state.colors)).chance(remaining, COST[second.action_type])


def reconsider(game, road):
    if road.action_type != T.BUILD_ROAD:
        return road
    legal = {a.action_type for a in game.playable_actions}
    if not {T.END_TURN, T.BUILD_SETTLEMENT} <= legal or game.state.free_roads_available:
        return road
    actor = road.color
    points = get_actual_victory_points(game.state, actor)
    if not 3 <= points <= 7 or game.vps_to_win != 10 or len(game.state.colors) != 4:
        return road
    if any(get_visible_victory_points(game.state, c) >= 8 for c in game.state.colors if c != actor):
        return road
    # Keep the existing line when both purchases fit in the hand.
    if min(get_player_freqdeck(game.state, actor)[:2]) >= 2:
        return road
    site = next(a for a, _ in options(game, road) if a.action_type == T.BUILD_SETTLEMENT)
    if road_context(game, road) == "award":
        # A two-point award warrants a margin before deferring it for production.
        if follow_up(game, site, road) < follow_up(game, road, site) + .15:
            return road
    return site


class BotPlayer(Incumbent):
    LABEL = "road and site experiment"

    def decide(self, game, playable_actions):
        return reconsider(game, super().decide(game, playable_actions))
