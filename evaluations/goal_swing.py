"""Estimate the incremental win risk of enabling a Road capture plus a draw."""
from collections import Counter
from math import comb

from catanatron.models.enums import ActionType as T
from catanatron.state_functions import (
    get_actual_victory_points, get_dev_cards_in_hand, get_player_freqdeck,
    get_visible_victory_points, player_num_resource_cards,
)

from bots.endgame import rates
from bots.player import unseen_development
from bots.practice import Expert
from bots.v20_5 import PlanningBoard
from bots.v23 import cached_distance, exchange, shortage


def win_mass(pool, points_needed, held, draws):
    """Chance of enough VPs among held cards and new draws, without replacement.

    Exclude hands that have already won before taking Road. The random-card
    prior is approximate because older cards are selected by their play history.
    """
    points = pool[1]
    others = sum(pool) - points
    if points_needed > min(held + draws, points) or held + draws > sum(pool):
        return 0.
    mass = win = 0
    for hidden in range(min(held, points, points_needed + 1) + 1):
        ways = comb(points, hidden) * comb(others, held - hidden)
        if not ways:
            continue
        for lucky in range(draws + 1):
            count = ways * comb(points - hidden, lucky) * comb(others - held + hidden, draws - lucky)
            mass += count
            if hidden + lucky >= points_needed:
                win += count
    return win / mass if mass else 0.


def added_risk(game, move, memory):
    """Only count a capture enabled by the actual terms, including a counter.

    The active player decides whether to close. Do not offset winning hands
    with incompatible or worse hands where they could just decline.
    """
    state, hero = game.state, move.color
    rival = state.colors[state.current_turn_index]
    if (hero == rival or state.board.road_color == rival or not state.development_listdeck
            or game.vps_to_win != 10 or len(state.colors) != 4 or not memory or not memory.matches(game)):
        return 0.
    need = game.vps_to_win - get_visible_victory_points(state, rival) - 2
    held = get_dev_cards_in_hand(state, rival)
    draws = min(2, len(state.development_listdeck))
    if need <= 0 or need > held + draws:
        return 0.
    pay, receive = move.value[:5], move.value[5:10]  # Active player's perspective.
    sizes = {c: player_num_resource_cards(state, c) for c in state.colors}
    size = sizes[rival] - sum(pay) + sum(receive)
    limit = min(3, (size - 3 * max(1, need - held)) // 2)
    if limit < 1:
        return 0.
    pool = unseen_development(state, hero)
    if need > pool[1]:
        return 0.
    board = PlanningBoard.snapshot(state.board)
    distance = cached_distance(board, rival, limit)
    if not distance:
        return 0.
    prices = rates(board, rival)
    costs = [(distance, distance, n, n, n) for n in range(draws + 1)]
    chances = [win_mass(pool, need, held, n) for n in range(draws + 1)]

    def affordable(cards):
        return next((n for n in reversed(range(len(costs)))
                     if not shortage(cards, costs[n], prices, state.resource_freqdeck)), -1)

    own = get_player_freqdeck(state, hero)
    worlds = memory.posterior(own, sizes, True)[2].get(rival, ())
    risk = 0.
    for hand, count in Counter(worlds).items():
        after = exchange(hand, pay, receive)
        if min(after) < 0:
            continue
        bought = affordable(after)
        if bought > 0:
            before = affordable(hand)
            risk += count * max(0., chances[bought] - (chances[before] if before >= 0 else 0.))
    return risk / len(worlds) if worlds else 0.


class Candidate(Expert):
    def decide(self, game, playable_actions):
        move = super().decide(game, playable_actions)
        if move.action_type not in (T.ACCEPT_TRADE, T.COUNTER_TRADE):
            return move
        # A strong counterprice may still cost our own Road before we can
        # spend it. Accept more risk if our own finish is near.
        threshold = .01 if game.state.board.road_color == self.color else .05
        if get_actual_victory_points(game.state, self.color) >= game.vps_to_win - 2:
            threshold = .20
        if added_risk(game, move, getattr(self, "_hand_memory", None)) >= threshold:
            return next((a for a in playable_actions if a.action_type == T.REJECT_TRADE), move)
        return move
