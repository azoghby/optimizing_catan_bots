"""Test a port-funded development draw before passing one point from victory."""
from catanatron.models.enums import ActionType as T, RESOURCES

from .army_draw import point_draw_chance
from .land_strategy import DEVELOPMENT
from .turn_search import fund
from .v20_negotiation import Fast211


def draw_option(color, hand, board, actions, table):
    if table.own_points != table.target_points - 1 or not table.unseen_development or not table.bank:
        return None
    if sum(max(0, n - h) for h, n in zip(hand, DEVELOPMENT)) != 1:
        return None
    ports = board.get_player_port_resources(color)
    rates = tuple(2 if r in ports else 3 if None in ports else 4 for r in RESOURCES)
    purchase = fund(DEVELOPMENT, hand, table.bank, rates, (0,)*5)
    if not purchase:
        return None
    move = next((a for a in actions if a.action_type == T.MARITIME_TRADE and a.value == purchase[2]), None)
    if not move:
        return None
    chance = point_draw_chance(table, color, table.unseen_development)
    if chance > 0:
        return move, chance


class LastPoint(Fast211):
    def select_move(self, color, hand, board, actions, offered, table):
        move = super().select_move(color, hand, board, actions, offered, table)
        if move.action_type == T.END_TURN:
            option = draw_option(color, hand, board, actions, table)
            if option:
                return option[0]
        return move


class PracticeFast(LastPoint):
    """Keep the isolated draw policy available for paired evaluation."""
    defend_road_trades = True
