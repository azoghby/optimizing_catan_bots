"""OpenHex experiment. Price Monopoly from the visible bank and verify cashouts."""

from dataclasses import replace

from catanatron.models.decks import starting_resource_bank
from catanatron.models.enums import RESOURCES, ActionType as T

from bots.intelligence import production_rates
from bots.land_strategy import LandPlan
from bots.practice import Expert
from bots.turn_search import search_builds
from bots.v20_5 import PlanningBoard


def public_pool(color, hand, table):
    """Total across opponents, without assigning any resource to an individual."""
    if len(table.bank) != len(RESOURCES):
        return None
    pool = tuple(
        total - bank - own
        for total, bank, own in zip(starting_resource_bank(), table.bank, hand, strict=True)
    )
    # An incomplete view or a variant with a different stock cannot support this inference.
    if min(pool) < 0 or sum(pool) != sum(s.hand_size for s in table.seats if s.color != color):
        return None
    return pool


def monopoly_finish(color, hand, board, actions, table, pool, move):
    """Prefer a demonstrated finish to a speculative draw or a larger haul."""
    gap = table.target_points - table.own_points
    if gap not in (1, 2, 3):
        return None
    if gap == 1 and move.action_type in (T.BUILD_CITY, T.BUILD_SETTLEMENT):
        return None
    if move.action_type == T.PLAY_KNIGHT_CARD and gap <= 2:
        own = next(s for s in table.seats if s.color == color)
        holder = next((s for s in table.seats if s.has_army), None)
        if not own.has_army and own.knights >= max(2, holder.knights if holder else 0):
            return None
    plan = PlanningBoard.snapshot(board)
    income = dict(zip(RESOURCES, production_rates(board, [s.color for s in table.seats])[color]))
    # LandPlan copies the public board for hypothetical builds. Supplying
    # Monopoly as the first move lets search_builds validate exchanges,
    # available pieces, road connectivity and award changes after the haul.
    if search_builds(LandPlan(color, hand, plan, table, income), actions, move)[1]:
        return None
    draws = [a for a in actions if a.action_type == T.PLAY_MONOPOLY]
    for draw in sorted(draws, key=lambda a: a != move):
        i = RESOURCES.index(draw.value)
        if not pool[i]:
            continue
        after = list(hand)
        after[i] += pool[i]
        land = LandPlan(color, after, plan, table, income)
        if search_builds(land, actions, move, draw)[1]:
            return draw
    return None


class Candidate(Expert):
    """For OpenHex's public resource counts. No opponent hand or deck reads."""

    def select_move(self, color, hand, board, actions, offered, table):
        kinds = {a.action_type for a in actions}
        if T.PLAY_MONOPOLY not in kinds or T.END_TURN not in kinds:
            return super().select_move(color, hand, board, actions, offered, table)
        pool = public_pool(color, hand, table)
        if pool is None:
            return super().select_move(color, hand, board, actions, offered, table)
        table = replace(table, monopoly_worlds=(pool,), card_port_builds=True)
        move = super().select_move(color, hand, board, actions, offered, table)
        return monopoly_finish(color, hand, board, actions, table, pool, move) or move
