"""Test whether low-impact off-turn swaps give the proposer an extra draw."""

from collections import Counter

from catanatron.models.enums import ActionType as T
from catanatron.state_functions import (
    get_actual_victory_points, get_player_freqdeck, player_num_resource_cards,
)

from bots.endgame import rates
from bots.land_strategy import DEVELOPMENT
from bots.practice import Expert
from bots.trade_policy import PublicSeat
from bots.v23 import exchange, routes, shortage


def extra_draw(worlds, give, ask, prices, bank, remaining):
    """Count only compatible samples where the exchange unlocks a first or second draw.

    Incompatible samples count against intervention. A shaky reconstruction of
    the offerer's cards should leave Expert's normal valuation in control.
    """
    costs = (DEVELOPMENT, tuple(2 * n for n in DEVELOPMENT))[:remaining]
    enabled = 0
    for cards, count in Counter(worlds).items():
        after = exchange(cards, give, ask)
        if min(after) < 0:
            continue
        for cost in costs:
            if shortage(after, cost, prices, bank) == 0 and shortage(cards, cost, prices, bank):
                enabled += count
                break
    return bool(worlds) and 4 * enabled >= 3 * len(worlds)


def finances_draw(game, move, memory):
    state, hero = game.state, move.color
    proposer = state.colors[state.current_turn_index]
    remaining = len(state.development_listdeck)
    if (proposer == hero or not remaining or len(state.colors) != 4 or game.vps_to_win != 10
            or not memory or not memory.matches(game)):
        return False
    give, ask = move.value[:5], move.value[5:10]  # Proposer's perspective.
    if sum(give) > sum(ask):
        return False  # Preserve favorable card counts.
    points = get_actual_victory_points(state, hero)
    if points >= game.vps_to_win - 2:
        return False  # Leave final-turn possibilities to the closing policy.
    sizes = {c: player_num_resource_cards(state, c) for c in state.colors}
    if sizes[proposer] - sum(give) + sum(ask) < 3:
        return False
    hand = tuple(get_player_freqdeck(state, hero))
    bank = state.resource_freqdeck
    worlds = memory.posterior(hand, sizes, True)[2].get(proposer, ())
    if not extra_draw(worlds, give, ask, rates(state.board, proposer), bank, remaining):
        return False

    # Preserve a newly payable project, a route now one card away, or the
    # ability to draw a second card. Include bank and port substitutions.
    after = exchange(hand, ask, give)
    prices = rates(state.board, hero)
    seat = PublicSeat(hero, points, sizes[hero], has_road=state.board.road_color == hero)
    for cost, *_ in routes(state.board, seat, remaining, game.vps_to_win):
        gap = shortage(after, cost, prices, bank)
        if gap <= 1 and gap < shortage(hand, cost, prices, bank):
            return False
    return not extra_draw((hand,), ask, give, prices, bank, remaining)


class Candidate(Expert):
    def decide(self, game, playable_actions):
        move = super().decide(game, playable_actions)
        if move.action_type == T.ACCEPT_TRADE and finances_draw(
                game, move, getattr(self, "_hand_memory", None)):
            return next((a for a in playable_actions if a.action_type == T.REJECT_TRADE), move)
        return move
