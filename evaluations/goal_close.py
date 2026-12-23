"""OpenHex experiment: protect endgame city lines from competing card actions."""

from catanatron.models.enums import ActionType as T, RESOURCES
from catanatron.state_functions import (
    get_actual_victory_points, get_largest_army, get_played_dev_cards, get_player_freqdeck,
)

from bots.endgame import rates
from bots.land_strategy import CITY, DEVELOPMENT
from bots.practice import Expert
from bots.turn_search import fund
from .goal_tactics import public_pool


def can_upgrade(board, color):
    buildings = list(board.buildings.values())
    return (color, "SETTLEMENT") in buildings and buildings.count((color, "CITY")) < 4


def monopoly_city(color, hand, board, actions, table):
    """Roll before using our only card play, then recheck stock after payouts."""
    if not 1 <= table.target_points - table.own_points <= 3:
        return
    draws = [a for a in actions if a.action_type == T.PLAY_MONOPOLY]
    if not draws or not can_upgrade(board, color):
        return
    roll = next((a for a in actions if a.action_type == T.ROLL), None)
    if roll and sum(hand) > table.discard_limit:
        return
    own = next(s for s in table.seats if s.color == color)
    army = max([2] + [s.knights for s in table.seats if s.has_army])
    if not own.has_army and own.knights >= army:
        return  # A Knight scores two now.
    pool = public_pool(color, hand, table)
    if pool is None or fund(CITY, hand, table.bank, rates(board, color), (0,) * 5):
        return
    # Require an outright upgrade from a multi-card shortfall. Keep the
    # unblock/steal if a single stolen card could also complete the city.
    missing = [i for i, n in enumerate(CITY) if hand[i] < n]
    if len(missing) == 1:
        i = missing[0]
        if 2 <= CITY[i] - hand[i] <= pool[i] and pool[i] >= 3:
            draw = next((a for a in draws if a.value == RESOURCES[i]), None)
            if draw:
                return roll or draw


def continue_city(game, actions, color):
    """Don't let the midgame reranker spend a funded upgrade mid-payment."""
    state = game.state
    if get_actual_victory_points(state, color) != game.vps_to_win - 3:
        return
    if not state.action_records or not can_upgrade(state.board, color):
        return
    last = state.action_records[-1].action
    if last.color != color or last.action_type not in (T.MARITIME_TRADE, T.PLAY_MONOPOLY):
        return
    owner, knights = get_largest_army(state)
    if owner != color and get_played_dev_cards(state, color, "KNIGHT") + 1 >= max(2, knights or 0):
        return  # Preserve the existing valuation within two plays of Army.
    hand = get_player_freqdeck(state, color)
    ratios = rates(state.board, color)
    payment = fund(CITY, hand, state.resource_freqdeck, ratios, (0,) * 5)
    if not payment:
        return
    after = tuple(h - d for h, d in zip(hand, DEVELOPMENT))
    stock = tuple(b + d for b, d in zip(state.resource_freqdeck, DEVELOPMENT))
    if fund(CITY, after, stock, ratios, (0,) * 5):
        return  # Both purchases fit.
    if payment[2]:
        return next((a for a in actions if a.action_type == T.MARITIME_TRADE
                     and a.value == payment[2]), None)
    return max((a for a in actions if a.action_type == T.BUILD_CITY),
               key=lambda a: sum(state.board.map.node_production[a.value].values()), default=None)


class Candidate(Expert):
    def select_move(self, color, hand, board, actions, offered, table):
        move = super().select_move(color, hand, board, actions, offered, table)
        if move.action_type == T.PLAY_KNIGHT_CARD:
            return monopoly_city(color, hand, board, actions, table) or move
        return move

    def decide(self, game, playable_actions):
        move = super().decide(game, playable_actions)
        if move.action_type == T.BUY_DEVELOPMENT_CARD:
            return continue_city(game, playable_actions, self.color) or move
        return move
