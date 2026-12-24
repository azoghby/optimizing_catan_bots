"""Isolated Sites finisher with a separate search for each road budget."""

from copy import copy

from catanatron import state_functions as sf
from catanatron.models.enums import Action, ActionType as T

from bots.v23 import exchange
from .goal_rfinish import finish as original, witness
from .goal_v2sites import Candidate as Sites


def _split(state, hero, hand, gap):
    """Evaluate paid roads and the two free roads as distinct decision trees.

    A shared four-edge horizon can select Monopoly or Plenty, then shrink
    to three after that card is consumed. Only Road Building may depend on
    free edges. Model its follow-up with the same prompt used after play.
    """
    paid = copy(state)
    paid.player_state = state.player_state.copy()
    paid.player_state[sf.player_key(state, hero) + "_ROAD_BUILDING_OWNED_AT_START"] = False
    move = witness(paid, hero, hand, gap)
    if move:
        return move
    free = copy(state)
    free.is_road_building = True
    free.free_roads_available = 2
    if witness(free, hero, hand, gap):
        return Action(hero, T.PLAY_ROAD_BUILDING, None)


def finish(state, hero, actions, gap):
    if state.is_road_building:
        return original(state, hero, actions, gap)
    kinds = {a.action_type for a in actions}
    if not kinds.intersection((T.ROLL, T.END_TURN, T.CANCEL_TRADE)):
        return
    road_card = sf.player_can_play_dev(state, hero, "ROAD_BUILDING")
    # Four existing roads plus one connection can also win a settlement
    # cut. The previous small-hand gate required five already on the board.
    cut = (gap > 1 and state.board.road_color not in (hero, None)
           and sum(c == hero for c in state.board.roads.values()) == 8)
    if not road_card and not cut:
        return original(state, hero, actions, gap)

    hand = tuple(sf.get_player_freqdeck(state, hero))
    confirms = [(a, exchange(hand, a.value[:5], a.value[5:10]))
                for a in actions if a.action_type == T.CONFIRM_TRADE]
    if (not road_card and max([sum(hand)] + [sum(h) for _, h in confirms]) < 6
            and not any(sf.player_can_play_dev(state, hero, card) for card in ("MONOPOLY", "YEAR_OF_PLENTY"))):
        return
    find = _split if road_card else witness
    move = find(state, hero, hand, gap)
    if T.CANCEL_TRADE not in kinds:
        return move if move in actions else None
    if move:
        return next(a for a in actions if a.action_type == T.CANCEL_TRADE)
    for action, received in confirms:
        if min(received) >= 0 and find(state, hero, received, gap):
            return action


class Candidate(Sites):
    LABEL = "Sites separated road budgets"

    def decide(self, game, playable_actions):
        s, hero = game.state, self.color
        if (game.vps_to_win == 10 and len(s.colors) == 4 and not s.is_initial_build_phase
                and s.current_color() == hero and s.colors[s.current_turn_index] == hero):
            gap = 10 - sf.get_actual_victory_points(s, hero)
            if 1 <= gap <= 4:
                move = finish(s, hero, playable_actions, gap)
                if move:
                    self.last_search = None
                    return move
        return super().decide(game, playable_actions)
