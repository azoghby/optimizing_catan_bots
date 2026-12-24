"""Sites isolate. Reserve an extension before spending a development play."""

from catanatron import state_functions as sf
from catanatron.models.enums import ActionType as T, RESOURCES

from bots.land_strategy import ROAD, SETTLEMENT
from bots.v20_5 import PlanningBoard
from .goal_rguard import capture_in_two, has_army
from .goal_rfinish import finish
from .goal_v2sites import Candidate as Sites
from .goal_v2threat import army_possible
from .goal_v2win import extensions, secure


def extension(board, hero, rival):
    """Choose only an edge that increases the length and the capture distance."""
    before = capture_in_two(board, rival)
    if before == 3:
        return
    best = None
    score = (before, board.road_length, 0)
    for trial, path in extensions(board, hero, 1):
        if not path or trial.road_length <= board.road_length:
            continue
        after = capture_in_two(trial, rival)
        if after <= before:
            continue
        production = max((sum(6 - abs(7 - t.number) for t in trial.map.adjacent_tiles[n]
                              if t.resource) for n in trial.buildable_node_ids(hero)), default=0)
        if (after, trial.road_length, production) > score:
            score = after, trial.road_length, production
            best = path[0]
    return best


def reserve(game, hero, actions, original):
    s = game.state
    if (len(s.colors) != 4 or game.vps_to_win != 10 or s.is_initial_build_phase
            or s.colors[s.current_turn_index] != hero or s.current_color() != hero
            or s.board.road_color != hero or not sf.player_has_rolled(s, hero)):
        return
    if s.player_state[sf.player_key(s, hero) + "_ROADS_AVAILABLE"] <= 0:
        return
    # Five visible points including Army can become ten via Road, a settlement
    # and two hidden points. Avoid assuming the identity of any down card.
    rival = next((c for c in s.colors if c != hero and has_army(s, c)), None)
    if not rival:
        return
    visible = sf.get_visible_victory_points(s, rival)
    if visible < 5 or visible + sf.get_dev_cards_in_hand(s, rival) < 7:
        return
    kinds = {a.action_type for a in actions}
    if T.END_TURN not in kinds and not s.is_road_building:
        return
    if not kinds.intersection((T.BUILD_ROAD, T.PLAY_ROAD_BUILDING, T.PLAY_YEAR_OF_PLENTY)):
        return
    if T.PLAY_KNIGHT_CARD in kinds and army_possible(s, hero):
        return
    if original.action_type in (T.BUILD_SETTLEMENT, T.BUILD_CITY):
        return
    board = PlanningBoard.snapshot(s.board)
    move = extension(board, hero, rival)
    if not move:
        return
    gap = 10 - sf.get_actual_victory_points(s, hero)
    if gap <= 0 or (gap <= 4 and (secure(Sites(hero), game, actions) or finish(s, hero, actions, gap))):
        return

    # Reserve a settlement already available. A city shares neither resource
    # with a road and can be built first, before a draw consumes its ore.
    hand = tuple(sf.get_player_freqdeck(s, hero))
    if s.is_road_building:
        return move if move in actions else None
    need = tuple(n + b * int(T.BUILD_SETTLEMENT in kinds and T.BUILD_CITY not in kinds)
                 for n, b in zip(ROAD, SETTLEMENT))
    missing = tuple(max(0, n - h) for n, h in zip(need, hand))
    plan = next((a for a in actions if a.action_type == T.PLAY_ROAD_BUILDING), None)
    if not plan and not any(missing) and move in actions:
        plan = move
    if not plan:
        options = [a for a in actions if a.action_type == T.PLAY_YEAR_OF_PLENTY and len(a.value) == 2
                   and all(a.value.count(r) >= n for r, n in zip(RESOURCES, missing))]
        if not options:
            return
        plan = min(options, key=lambda a: (sum(hand[RESOURCES.index(r)] for r in a.value), a.value))
    if T.BUILD_CITY in kinds:
        return max((a for a in actions if a.action_type == T.BUILD_CITY),
                   key=lambda a: sum(6 - abs(7 - t.number) for t in board.map.adjacent_tiles[a.value]
                                     if t.resource))
    return plan


class Candidate(Sites):
    LABEL = "Sites road shield"

    def decide(self, game, playable_actions):
        choice = super().decide(game, playable_actions)
        return reserve(game, self.color, playable_actions, choice) or choice
