"""Require a concrete benefit before helping the most dangerous proposer."""
import numpy as np

from catanatron.models.enums import ActionType as T
from catanatron.state_functions import (
    get_actual_victory_points, get_player_freqdeck, get_visible_victory_points,
)
from .v19 import outlook
from .v20_7 import Fast27, pressure


def negotiate(game, actions, base):
    """Guard binding responses, including the counteroffers omitted by v19."""
    if base.action_type not in (T.ACCEPT_TRADE, T.COUNTER_TRADE):
        return base
    state, hero = game.state, base.color
    if game.vps_to_win != 10 or len(state.colors) != 4:
        return base
    proposer = state.colors[state.current_turn_index]
    turns = (state.colors.index(hero) - state.current_turn_index) % 4
    reject = next((a for a in actions if a.action_type == T.REJECT_TRADE), None)
    if not turns or reject is None:
        return base
    leader = (get_visible_victory_points(state, proposer) >= 4
              and pressure(state, hero)[proposer] >= .8)
    if not leader and base.action_type == T.ACCEPT_TRADE:
        return base  # Already checked by v19.
    hand = np.array(get_player_freqdeck(state, hero))
    closing = get_actual_victory_points(state, hero) >= 9

    def value(cards):
        return outlook(state.board, hero, cards, state.discard_limit, turns, closing)

    take, pay = base.value[:5], base.value[5:10]
    after = hand + take - np.array(pay)
    before = value(hand)
    gain = value(after) - before
    if gain < -.09:
        return reject
    if not leader or sum(take) > sum(pay) or gain >= .1:
        return base
    if base.action_type == T.COUNTER_TRADE:
        return reject
    # Preserve the proposer's explicit needs. Ask them to add one card
    # when their public hand size and the public bank allow that payment.
    from catanatron.state_functions import player_num_resource_cards
    if sum(take) >= player_num_resource_cards(state, proposer):
        return reject
    candidates = []
    for i, n in enumerate(take):
        if pay[i] or 19 - state.resource_freqdeck[i] - hand[i] <= n:
            continue
        extra = tuple(int(i == j) for j in range(5))
        terms = tuple(x+y for x, y in zip(take, extra)) + tuple(pay)
        candidates.append((value(after + extra), terms))
    if not candidates:
        return reject
    score, terms = max(candidates)
    if score < before + .1:
        return reject
    return base._replace(action_type=T.COUNTER_TRADE, value=terms)


class CounterPlayer(Fast27):
    LABEL = "Fast counter"

    def decide(self, game, playable_actions):
        return negotiate(game, playable_actions, super().decide(game, playable_actions))
